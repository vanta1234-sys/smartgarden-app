<?php
/**
 * SmartGarden.gr - Video render worker.
 *
 * Does the slow half of the pipeline for one job: fetches narration, draws the frames,
 * and drives ffmpeg. Runs either detached from the CLI (normal path, so nothing is tied to
 * an HTTP request that LiteSpeed would time out) or included inline by video-render.php
 * when no PHP CLI binary is available.
 *
 *   CLI:    php video-worker.php /path/to/job/dir
 *   inline: define SG_JOB_DIR, then require this file.
 */

if (!defined('SG_JOB_DIR')) {
    if (PHP_SAPI !== 'cli' || !isset($argv[1])) {
        fwrite(STDERR, "Usage: php video-worker.php <job-dir>\n");
        exit(1);
    }
    define('SG_JOB_DIR', $argv[1]);
}

// The frame size is a constant in video-lib.php, so the job has to be peeked at before that
// file is parsed. Reading it twice costs nothing and keeps the mode in one place.
$sgPeek = @json_decode((string) @file_get_contents(SG_JOB_DIR . '/job.json'), true);
$GLOBALS['SG_VIDEO_MODE'] = (is_array($sgPeek) && ($sgPeek['mode'] ?? '') === 'long') ? 'long' : 'short';

require_once __DIR__ . '/video-lib.php';
require_once __DIR__ . '/notify.php';

@set_time_limit(0);
// Back to 512M for both. Raising long form to 768M was speculative headroom it never
// needed — the scene loop handles one scene at a time and the bytes live on disk — and
// PHP's allocator does not hand freed chunks back to the OS, so the only real effect was
// to let this process sit on memory that the ffmpeg it spawns is then killed for wanting.
@ini_set('memory_limit', '512M');

sg_run_job(SG_JOB_DIR);

// ============================================================================

function sg_status($dir, $state, $progress, $message, $extra = array()) {
    $status = array_merge(array(
        'state' => $state,
        'progress' => $progress,
        'message' => $message,
        'updated' => date('c'),
    ), $extra);
    @file_put_contents($dir . '/status.json', json_encode($status, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE));
    return $status;
}

function sg_log($dir, $line) {
    @file_put_contents($dir . '/render.log', date('H:i:s') . ' ' . $line . "\n", FILE_APPEND);
}

/** Runs a command and returns everything it printed as one text ("" when it printed nothing). */
function sg_sh($cmd) {
    $lines = array();
    @exec($cmd, $lines);
    return implode("\n", $lines);
}

/** Probe a media file's duration in seconds. */
function sg_duration($ffprobe, $file) {
    $cmd = escapeshellarg($ffprobe) . ' -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 '
         . escapeshellarg($file) . ' 2>&1';
    $out = sg_sh($cmd);
    $val = is_string($out) ? (float) trim($out) : 0.0;
    return $val > 0 ? $val : 0.0;
}

/**
 * Real length of an audio file, by decoding it.
 *
 * The narration comes from a live relay whose MP3 header is not trustworthy, so ffprobe's
 * duration can be short. Measured on a finished Short: speech ended 0.0-0.1 s after the picture
 * had already changed, i.e. the last syllable was cut. Decoding the whole file to a null sink
 * and reading the final timestamp gives the length of the sound that is actually there.
 */
function sg_audio_decoded_duration($ffmpeg, $file) {
    $cmd = escapeshellarg($ffmpeg) . ' -hide_banner -nostats -i ' . escapeshellarg($file) . ' -f null - 2>&1';
    $out = sg_sh($cmd);
    if (!is_string($out)) return 0.0;
    if (!preg_match_all('/time=(\d+):(\d+):(\d+(?:\.\d+)?)/', $out, $m, PREG_SET_ORDER) || !count($m)) return 0.0;
    $last = $m[count($m) - 1];
    return ((int) $last[1]) * 3600 + ((int) $last[2]) * 60 + (float) $last[3];
}

/**
 * The secret that proves a call to tts-edge.php (Gemini) or tiktok-publish.php comes from this server's own pipeline. It lives in
 * internal_secret.txt above the web root and is never in the repository, whose cron key is public. Empty string when the file is
 * missing: those endpoints then refuse the call, which fails the job loudly instead of leaving them open.
 */
function sg_internal_secret() {
    $f = dirname(__DIR__) . '/internal_secret.txt';
    return is_file($f) ? trim((string) @file_get_contents($f)) : '';
}

/** POST form fields and return the body (empty string on failure), with the HTTP status in $status. $headers: extra header lines. */
function sg_http_post($url, $fields, $timeout, &$status, $headers = array()) {
    $ch = curl_init($url);
    curl_setopt_array($ch, array(
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_POST => true,
        CURLOPT_POSTFIELDS => http_build_query($fields),
        CURLOPT_TIMEOUT => $timeout,
        CURLOPT_HTTPHEADER => $headers,
        CURLOPT_USERAGENT => 'Mozilla/5.0 (compatible; SmartGardenBot/1.0; +https://smartgarden.gr)',
    ));
    $body = curl_exec($ch);
    $status = (int) curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);
    return is_string($body) ? $body : '';
}

/** GET a URL and return the body (empty string on failure), with the HTTP status in $status. */
function sg_http_get($url, $timeout, &$status) {
    $ch = curl_init($url);
    curl_setopt_array($ch, array(
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_FOLLOWLOCATION => true,
        CURLOPT_TIMEOUT => $timeout,
        CURLOPT_USERAGENT => 'Mozilla/5.0 (compatible; SmartGardenBot/1.0; +https://smartgarden.gr)',
    ));
    $body = curl_exec($ch);
    $status = (int) curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);
    return is_string($body) ? $body : '';
}

/**
 * The Gemini TTS models, in the order they are tried when a video starts. The first one is THE voice: the owner heard
 * the 2026-10-16 test Short (gemini-3.8-flash-tts, Kore) and asked for every video to sound exactly like it; the others are
 * only for the day that one has run out (the 3.8 lite model is the closest relative). Each has its own free allowance of
 * 10 requests a day (gemini-3.8-flash-tts also 3 a minute), so a model that has run out hands the next video
 * to the next one. Within one video the model never changes: it is the voice.
 */
function sg_gemini_models() {
    // The owner wants every video in the voice of the 2026-10-16 test Short, and the other models sound different, so by default
    // ONLY that model is used: when it is out for the day the video is not made (and the owner is told) rather than made in
    // another voice. Set SG_TTS_ALLOW_OTHER_VOICES to true in notify.php to allow the others as a fallback.
    if (defined('SG_TTS_ALLOW_OTHER_VOICES') && SG_TTS_ALLOW_OTHER_VOICES) {
        return array('gemini-3.8-flash-tts', 'gemini-3.8-flash-lite-tts', 'gemini-3.1-flash-tts-preview', 'gemini-2.5-flash-preview-tts');
    }
    return array('gemini-3.8-flash-tts');
}

/**
 * One scene of narration from Gemini, on a model chosen for the whole video.
 * Returns true with the audio written to $dest; false when this model cannot do it (out for the day, or
 * it kept failing). $dayOut is set when the model's daily allowance is gone.
 */
function sg_gemini_scene($clean, $dest, $model, $dir, &$dayOut) {
    static $nextOk = array();
    $dayOut = false;
    // A line that was narrated before, by this model, is not asked for again: a re-render after a wording fix then
    // costs one request per changed scene instead of one per scene, which matters when a model has 10 a day.
    // Kept in video-jobs/_tts-cache (the 48-hour sweep of old job folders takes it too, after two days of no use).
    $cacheDir = dirname($dir) . '/_tts-cache';
    $cacheFile = $cacheDir . '/' . sha1($model . '|Kore|' . $clean) . '.wav';
    if (is_file($cacheFile) && filesize($cacheFile) > 4000 && @copy($cacheFile, $dest)) {
        @touch($cacheFile);
        @touch($cacheDir);
        sg_log($dir, 'gemini ' . $model . ': scene narration reused from the cache');
        return true;
    }
    $perMinuteGap = strpos($model, 'gemini-3.8') === 0 ? 21 : 7; // 3.8 flash: 3 requests a minute
    for ($attempt = 0; $attempt < 5; $attempt++) {
        $wait = (isset($nextOk[$model]) ? $nextOk[$model] : 0) - microtime(true);
        if ($wait > 0) sleep((int) ceil($wait));
        $started = microtime(true);
        $url = 'https://smartgarden.gr/tts-edge.php?meta=1&engine=gemini&gmodel=' . rawurlencode($model);
        $status = 0;
        // POST: a chunk of several scenes does not fit in a URL. 100 s: Cloudflare cuts a request off at 100.
        $body = sg_http_post($url, array('text' => $clean), 100, $status, array('X-Internal: ' . sg_internal_secret()));
        $decoded = json_decode($body, true);
        if ($status === 200 && is_array($decoded) && !empty($decoded['audioBase64'])) {
            $bytes = base64_decode($decoded['audioBase64'], true);
            if ($bytes !== false && strlen($bytes) > 4000 && @file_put_contents($dest, $bytes)) {
                // Spaced by the per-minute limit and, whatever that is, by 1.3 x the scene's own length:
                // generation is faster than that and the free tier throttles on audio produced.
                $nextOk[$model] = $started + max($perMinuteGap, 1.3 * (strlen($bytes) / 48000));
                if (!is_dir($cacheDir)) @mkdir($cacheDir, 0755, true);
                // Written under a temporary name and renamed: a job killed halfway through the write (the host does that, exit 137)
                // must not leave a truncated WAV that every later render would reuse as a good scene.
                $tmpCache = $cacheFile . '.' . getmypid() . '.tmp';
                if (@file_put_contents($tmpCache, $bytes) === strlen($bytes)) @rename($tmpCache, $cacheFile); else @unlink($tmpCache);
                return true;
            }
        }
        if ($status === 429 && is_array($decoded)) {
            if (($decoded['quota'] ?? '') === 'day') { $dayOut = true; sg_log($dir, 'gemini ' . $model . ': daily allowance used up'); return false; }
            $retry = (int) ($decoded['retryAfter'] ?? 0);
            sg_log($dir, 'gemini ' . $model . ': rate limited, waiting ' . max(20, min(70, $retry ?: 40)) . 's');
            sleep(max(20, min(70, $retry ?: 40)));
            continue;
        }
        sg_log($dir, 'gemini ' . $model . ': attempt ' . ($attempt + 1) . ' gave nothing usable (HTTP ' . $status . ')');
        sleep(5);
    }
    return false;
}

/**
 * Fetch Greek narration for one line.
 *
 * Engines: 'gemini' (Google's official TTS, free tier; the model is picked on the video's first scene and then
 * kept), 'edge' (Microsoft Edge's neural voice, currently down), 'google' (Translate TTS, the old robotic
 * voice). Both neural ones are reached through our own tts-edge.php, because it writes audio straight to the
 * output buffer and exits.
 *
 * $only pins the engine: 'gemini', 'edge' or 'google'. null means "best available": Gemini, then Edge, then
 * Google. The engine that actually answered is the return value, and the caller keeps every scene of a video on
 * the same one. For Gemini the model is remembered in $GLOBALS['sg_gemini_model'] once one has answered.
 */
function sg_fetch_tts($text, $dest, $dir, &$words = null, $only = null) {
    $words = array();
    $clean = trim(str_replace(array('«', '»'), '', $text));

    if ($only === null || $only === 'gemini') {
        $pinned = isset($GLOBALS['sg_gemini_model']) ? $GLOBALS['sg_gemini_model'] : null;
        $candidates = $pinned !== null ? array($pinned) : sg_gemini_models();
        foreach ($candidates as $model) {
            $dayOut = false;
            if (sg_gemini_scene($clean, $dest, $model, $dir, $dayOut)) {
                $GLOBALS['sg_gemini_model'] = $model;
                if ($pinned === null) sg_log($dir, 'gemini model for this video: ' . $model);
                return 'gemini';
            }
            // A model chosen for this video that fails mid-way is NOT swapped for another one (the voice would
            // change); only before the first scene is there anything to choose between.
            if ($pinned !== null) break;
        }
        if ($only === 'gemini') { @unlink($dest); return null; }
    }

    // meta=1 returns the audio together with the time each word is spoken (Edge only). Both have to
    // come from the same synthesis: asking twice would give timings for different audio.
    $metaFile = $dest . '.json';
    if ($only !== 'google' && $only !== 'gemini') {
        $status = 0;
        $body = sg_http_get('https://smartgarden.gr/tts-edge.php?meta=1&engine=edge&voice=el-GR-AthinaNeural&text=' . rawurlencode($clean), 60, $status);
        $decoded = json_decode($body, true);
        if ($status === 200 && !empty($decoded['audioBase64'])) {
            $bytes = base64_decode($decoded['audioBase64']);
            if ($bytes !== false && strlen($bytes) > 4000 && @file_put_contents($dest, $bytes)) {
                $words = isset($decoded['words']) ? $decoded['words'] : array();
                return 'edge';
            }
        }
    }
    @unlink($metaFile);

    // Plain audio, no timings (Edge only) — captions fall back to the static headline for this scene.
    $edge = 'https://smartgarden.gr/tts-edge.php?voice=el-GR-AthinaNeural&engine=edge&text=' . rawurlencode($clean);
    if ($only !== 'google' && $only !== 'gemini' && sg_fetch_to_file($edge, $dest, 60) && filesize($dest) > 4000) {
        // A 502 JSON error body would also be "a file"; real MP3 starts with ID3 or a frame sync.
        $head = (string) @file_get_contents($dest, false, null, 0, 3);
        if ($head === 'ID3' || (strlen($head) >= 2 && (ord($head[0]) === 0xFF))) {
            return 'edge';
        }
    }
    // In single-engine mode there is no fallback: a different voice halfway through a video is
    // worse than no video, so the caller retries or fails the job.
    if ($only === 'edge') { @unlink($dest); return null; }
    sg_log($dir, 'neural TTS failed (Gemini and Edge), falling back to Google for: ' . mb_substr($clean, 0, 40));
    @unlink($dest);
    // The whole line, not the first 190 characters of it. Google's own endpoint caps a
    // request at ~200 chars, but tts-greek.php already splits on clause boundaries and
    // concatenates the audio, so truncating here threw away what it would have read.
    // Long-form scenes average ~330 characters: every scene that fell back lost about 40%
    // of its words, mid-sentence, with no error. One render came out 581s instead of 910s
    // — five and a half minutes of narration gone, and it still reported success.
    $google = 'https://smartgarden.gr/tts-greek.php?text=' . rawurlencode($clean);
    if (sg_fetch_to_file($google, $dest, 90) && filesize($dest) > 2000) {
        sg_log($dir, 'google TTS: ' . mb_strlen($clean, 'UTF-8') . ' chars -> ' . filesize($dest) . ' bytes');
        return 'google';
    }
    return null;
}

/**
 * Long videos: the narration of several scenes at a time.
 *
 * A Gemini model gives 10 free requests a day per Google project, and a 15-minute video has 50+ scenes, so
 * consecutive scenes are narrated in ONE request (about 1,300 characters, a minute and a half of speech;
 * 1,500 worked, 2,050 failed) and the audio is cut back into scenes afterwards.
 *
 * The cut points are silences. Greek is spoken at a fairly steady pace, but not an exact one, so the silences are not
 * matched by position: every sentence is charged for how far its speed is from the chunk's average pace (a sentence
 * cannot be faster than 24.5 or slower than 6.5 characters a second), a long pause earns a little, and the cheapest
 * monotone assignment of silences to sentence ends wins. Checked on 2026-10-17 against four real chunks (one of
 * 106 s, one of 127 s): every sentence came out between 9 and 17 characters a second.
 */
function sg_chunk_plan($scenes, $maxChars) {
    $chunks = array();
    $cur = array();
    $len = 0;
    foreach ($scenes as $i => $sc) {
        $l = mb_strlen(trim((string) $sc['voiceover']), 'UTF-8') + 2;
        if (count($cur) && $len + $l > $maxChars) { $chunks[] = $cur; $cur = array(); $len = 0; }
        $cur[] = $i;
        $len += $l;
    }
    if (count($cur)) $chunks[] = $cur;
    return $chunks;
}

/** Silences of an audio file: array of array(start, end, duration, mid), away from the very start and end. */
function sg_find_silences($ffmpeg, $wav, $duration) {
    $cmd = escapeshellarg($ffmpeg) . ' -hide_banner -nostats -i ' . escapeshellarg($wav)
         . ' -af silencedetect=n=-42dB:d=0.10 -f null - 2>&1';
    $out = (string) sg_sh($cmd);
    // Read the start and end lines in the order ffmpeg prints them and pair each end with the start just before it. A silence at the very
    // start of the audio is printed with a NEGATIVE start ("silence_start: -0.0023"); matching starts and ends in two separate lists
    // dropped that one start and then paired every later start with the previous silence's end.
    preg_match_all('/silence_(start|end): (-?[0-9.]+)(?: \| silence_duration: ([0-9.]+))?/', $out, $ev, PREG_SET_ORDER);
    $sil = array();
    $open = null;
    foreach ($ev as $m) {
        if ($m[1] === 'start') { $open = max(0.0, (float) $m[2]); continue; }
        if ($open === null) continue;
        $e = (float) $m[2];
        $d = isset($m[3]) ? (float) $m[3] : max(0.0, $e - $open);
        $mid = ($open + $e) / 2;
        if ($mid > 0.4 && $mid < $duration - 0.4) $sil[] = array($open, $e, $d, $mid);
        $open = null;
    }
    return $sil;
}

/**
 * The time at which each scene ends in the chunk audio, or null when no consistent split exists.
 * $texts: the scenes' spoken texts in order. Returns array of cut times (one per scene boundary, count = scenes - 1).
 */
function sg_split_points($sil, $texts, $duration) {
    $sent = array(); // array(sceneIndex, length)
    foreach ($texts as $i => $t) {
        foreach ((array) preg_split('/(?<=[.!;?])\s+/u', trim((string) $t), -1, PREG_SPLIT_NO_EMPTY) as $p) {
            $p = trim($p);
            if ($p !== '') $sent[] = array($i, mb_strlen($p, 'UTF-8'));
        }
    }
    $S = count($sent);
    $M = count($sil);
    if ($S < 2 || $M < $S - 1) return null;
    $total = 0;
    foreach ($sent as $s) $total += $s[1];
    $rbar = $total / max(0.1, $duration);
    $INF = 1e18;
    $trans = function ($k, $t0, $t1, $endSil) use ($sent, $rbar, $INF) {
        $d = $t1 - $t0;
        $len = $sent[$k][1];
        if ($d <= 0 || $d < $len / 24.5 || $d > $len / 6.5) return $INF;
        return abs(log(($len / $d) / $rbar)) - 0.6 * min($endSil, 0.7);
    };
    $f = array();
    $back = array();
    for ($k = 0; $k < $S - 1; $k++) { $f[$k] = array_fill(0, $M, $INF); $back[$k] = array_fill(0, $M, -1); }
    for ($m = 0; $m < $M; $m++) $f[0][$m] = $trans(0, 0.0, $sil[$m][3], $sil[$m][2]);
    for ($k = 1; $k < $S - 1; $k++) {
        for ($m = 0; $m < $M; $m++) {
            $best = $INF;
            $bi = -1;
            for ($m2 = 0; $m2 < $m; $m2++) {
                if ($f[$k - 1][$m2] >= $INF) continue;
                $c = $f[$k - 1][$m2] + $trans($k, $sil[$m2][3], $sil[$m][3], $sil[$m][2]);
                if ($c < $best) { $best = $c; $bi = $m2; }
            }
            if ($bi >= 0) { $f[$k][$m] = $best; $back[$k][$m] = $bi; }
        }
    }
    $bestTotal = $INF;
    $bm = -1;
    for ($m = 0; $m < $M; $m++) {
        if ($f[$S - 2][$m] >= $INF) continue;
        $c = $trans($S - 1, $sil[$m][3], $duration, 0.0);
        if ($c >= $INF) continue;
        if ($f[$S - 2][$m] + $c < $bestTotal) { $bestTotal = $f[$S - 2][$m] + $c; $bm = $m; }
    }
    if ($bm < 0) return null;
    $pick = array_fill(0, $S - 1, 0);
    $m = $bm;
    for ($k = $S - 2; $k >= 0; $k--) { $pick[$k] = $m; $m = $back[$k][$m]; }
    // sentence boundaries that are also scene boundaries
    $cuts = array();
    for ($k = 0; $k < $S - 1; $k++) {
        if ($sent[$k][0] !== $sent[$k + 1][0]) $cuts[] = $sil[$pick[$k]][3];
    }
    return count($cuts) === count($texts) - 1 ? $cuts : null;
}

/**
 * Narrate scenes $idx (indices into $scenes) with ONE request and write scene{i}.mp3 (WAV content, like the Shorts') for each.
 * Returns true, or false when this model cannot (out for the day, or the audio does not split consistently).
 */
function sg_narrate_chunk($scenes, $idx, $dir, $model, $ffmpeg, $ffprobe, &$dayOut) {
    $texts = array();
    foreach ($idx as $i) $texts[] = trim(str_replace(array('«', '»'), '', (string) $scenes[$i]['voiceover']));
    $wav = $dir . '/chunk_' . $idx[0] . '.wav';
    $joined = implode("\n\n", $texts);
    if (!sg_gemini_scene($joined, $wav, $model, $dir, $dayOut)) return false;
    if (count($idx) === 1) { @rename($wav, $dir . '/scene' . $idx[0] . '.mp3'); return true; }
    $duration = max(sg_duration($ffprobe, $wav), sg_audio_decoded_duration($ffmpeg, $wav));
    // Cut points that were checked against what is actually heard (scripts/video-tools: repair.py + asr-check.php) sit beside the cached
    // chunk audio as <hash>.cuts.json. The pause-matching below is right for most chunks, but on 2026-10-18 the transcription of the garlic
    // video showed it one or two sentences late on a 4-scene chunk of numbered steps, and a hint file is how that is fixed without asking
    // Gemini for the audio again.
    $cuts = null;
    $fromHint = false;
    $hintFile = dirname($dir) . '/_tts-cache/' . sha1($model . '|Kore|' . $joined) . '.cuts.json';
    if (is_file($hintFile)) {
        $hint = json_decode((string) @file_get_contents($hintFile), true);
        if (is_array($hint) && isset($hint['cuts']) && count($hint['cuts']) === count($idx) - 1) {
            $prev = 0.0; $okHint = true;
            foreach ($hint['cuts'] as $c) { $c = (float) $c; if ($c <= $prev + 1.0 || $c >= $duration - 1.0) { $okHint = false; break; } $prev = $c; }
            if ($okHint) { $cuts = array_map('floatval', $hint['cuts']); $fromHint = true; sg_log($dir, 'chunk at scene ' . $idx[0] . ': cut points taken from the checked hint file'); }
        }
    }
    if ($cuts === null) $cuts = $duration > 1 ? sg_split_points(sg_find_silences($ffmpeg, $wav, $duration), $texts, $duration) : null;
    if ($cuts === null) {
        sg_log($dir, 'chunk at scene ' . $idx[0] . ': the audio does not split consistently into ' . count($idx) . ' scenes');
        @unlink($wav);
        return false;
    }
    $bounds = array_merge(array(0.0), $cuts, array($duration));
    $total = 0;
    foreach ($texts as $t) $total += mb_strlen($t, 'UTF-8');
    $avg = $total / $duration;
    // A scene whose pace is far from its chunk's was cut in the wrong place: better no video than narration that is a sentence off.
    // Cuts from the hint file were checked against what is actually heard, which is a better test than this pace guess: a short scene of long
    // words can legitimately sit outside +-50%, and rejecting it would throw away a chunk that already cost a day's request.
    foreach ($idx as $n => $i) {
        if ($fromHint) break;
        $rate = mb_strlen($texts[$n], 'UTF-8') / max(0.1, $bounds[$n + 1] - $bounds[$n]);
        if ($rate < $avg * 0.5 || $rate > $avg * 1.5) {
            sg_log($dir, sprintf('chunk at scene %d: scene %d would be %.1f chars/s against %.1f for the chunk, not trusting the cut', $idx[0], $i, $rate, $avg));
            @unlink($wav);
            return false;
        }
    }
    foreach ($idx as $n => $i) {
        $out = $dir . '/scene' . $i . '.mp3';
        $cmd = escapeshellarg($ffmpeg) . ' -y -hide_banner -loglevel error -i ' . escapeshellarg($wav)
             . ' -ss ' . sprintf('%.3f', $bounds[$n]) . ' -to ' . sprintf('%.3f', $bounds[$n + 1])
             . ' -c:a pcm_s16le -f wav ' . escapeshellarg($out) . ' 2>&1';
        sg_sh($cmd);
        if (!is_file($out) || filesize($out) < 4000) {
            sg_log($dir, 'chunk at scene ' . $idx[0] . ': cutting scene ' . $i . ' failed');
            @unlink($wav);
            return false;
        }
        $secs = $bounds[$n + 1] - $bounds[$n];
        sg_log($dir, sprintf('scene %d: %.1fs, %.1f chars/s (cut from a chunk of %d scenes)', $i, $secs, mb_strlen($texts[$n], 'UTF-8') / max(0.1, $secs), count($idx)));
    }
    @unlink($wav);
    return true;
}

/**
 * All the narration of a video, fetched BEFORE anything is encoded.
 *
 * One voice for the whole video, by construction: either every scene comes from the same Gemini model, or every
 * scene from Edge. A Gemini model has only 10 free requests a day, so if one runs out part-way (or keeps failing)
 * the scenes already fetched are dropped and the next model starts from scene one; the voice is never mixed. No
 * Google Translate voice, ever: the owner rejected it, better no video than that one.
 *
 * Returns array('engine' => 'gemini'|'edge', 'words' => array(sceneIndex => word timings)) with
 * scene{i}.mp3 written for every scene, or null when no neural voice could narrate the whole video.
 */
function sg_prefetch_narration($scenes, $dir, $ffmpeg, $ffprobe) {
    $n = count($scenes);
    $clean = function ($t) { return trim(str_replace(array('«', '»'), '', (string) $t)); };
    $drop = function () use ($n, $dir) { for ($k = 0; $k < $n; $k++) @unlink($dir . '/scene' . $k . '.mp3'); };

    // Ten requests a day per model and key on the free tier. A Short (up to 9 scenes) asks for one scene at a time,
    // which keeps every scene's timing exact. A longer video asks for about 1,400 characters (several scenes) per
    // request and cuts the audio back into scenes at the pauses (sg_narrate_chunk): 12 requests for a 16-minute video.
    $chunks = $n <= 9 ? null : sg_chunk_plan($scenes, 1400);
    foreach (sg_gemini_models() as $model) {
        $ok = true;
        $stoppedAt = '';
        if ($chunks === null) {
            for ($i = 0; $i < $n; $i++) {
                sg_status($dir, 'running', 4, 'Αφήγηση ' . ($i + 1) . ' από ' . $n . ' (' . $model . ')');
                $dayOut = false;
                if (!sg_gemini_scene($clean($scenes[$i]['voiceover']), $dir . '/scene' . $i . '.mp3', $model, $dir, $dayOut)) { $ok = false; $stoppedAt = 'scene ' . $i; break; }
            }
        } else {
            foreach ($chunks as $c => $idx) {
                sg_status($dir, 'running', 4, 'Αφήγηση: τμήμα ' . ($c + 1) . ' από ' . count($chunks) . ' (' . $model . ')');
                $dayOut = false;
                if (!sg_narrate_chunk($scenes, $idx, $dir, $model, $ffmpeg, $ffprobe, $dayOut)) { $ok = false; $stoppedAt = 'chunk ' . ($c + 1) . ' of ' . count($chunks) . ($dayOut ? ', daily allowance used up' : ''); break; }
            }
        }
        if ($ok) {
            sg_log($dir, 'voice: gemini model ' . $model . ' for all ' . $n . ' scenes' . ($chunks === null ? '' : ' (' . count($chunks) . ' requests)'));
            return array('engine' => 'gemini', 'words' => array());
        }
        $drop();
        sg_log($dir, 'voice: ' . $model . ' could not narrate the whole video (stopped at ' . $stoppedAt . '), trying the next model');
    }
    // A long video has no Edge fallback worth the name today (Edge is down), but if it is back it narrates scene by scene as before.

    $words = array();
    $ok = true;
    for ($i = 0; $i < $n; $i++) {
        sg_status($dir, 'running', 4, 'Αφήγηση ' . ($i + 1) . ' από ' . $n . ' (Edge)');
        $dest = $dir . '/scene' . $i . '.mp3';
        $got = null;
        $w = array();
        // The first scene is a probe: Edge has been down since 2026-10-13, and three tries of 60 s plus pauses on every failed video
        // only delay the error. Once Edge has answered for scene 0 the later scenes get the usual three tries.
        $tries = $i === 0 ? 1 : 3;
        for ($try = 0; $try < $tries && $got !== 'edge'; $try++) {
            if ($try > 0) sleep(6);
            $got = sg_fetch_tts($clean($scenes[$i]['voiceover']), $dest, $dir, $w, 'edge');
        }
        if ($got !== 'edge') { $ok = false; break; }
        $words[$i] = $w;
    }
    if ($ok) {
        sg_log($dir, 'voice: edge for all ' . $n . ' scenes');
        return array('engine' => 'edge', 'words' => $words);
    }
    $drop();
    return null;
}

function sg_run_job($dir) {
    unset($GLOBALS['sg_gemini_model']);
    $jobFile = $dir . '/job.json';
    if (!file_exists($jobFile)) { sg_status($dir, 'error', 0, 'job.json missing'); return; }
    $job = json_decode(file_get_contents($jobFile), true);
    if (!is_array($job)) { sg_status($dir, 'error', 0, 'job.json unreadable'); return; }

    $ffmpeg = $job['ffmpeg'];
    $ffprobe = $job['ffprobe'];
    $scenes = $job['script']['scenes'];
    $images = $job['sceneImages'];
    $n = count($scenes);

    sg_status($dir, 'running', 3, 'Ξεκινά η δημιουργία βίντεο');
    sg_log($dir, 'job start: ' . ($job['article']['slug'] ?? '?') . ' (' . $n . ' scenes)');

    // Six hours was what a 1 GB account could afford. The plan is 10 GB as of 2026-09-21
    // and the account sits at 759MB, so a finished render can be kept long enough to be
    // fetched the next day without re-rendering it. Forty-eight hours, with the three
    // faults that actually caused the outage fixed: failures clean up after themselves,
    // intermediates go the moment a render succeeds, and the delete descends.
    foreach ((array) glob(dirname($dir) . '/*', GLOB_ONLYDIR) as $old) {
        if ($old === $dir || filemtime($old) > time() - 172800) continue;
        sg_rmtree($old);
    }

    $sceneFiles = array();
    // Chapter marks for long form. YouTube builds a chapter list out of timestamps in the
    // description — first one at 0:00, at least three of them, none shorter than ten
    // seconds — and on a fifteen-minute video they are the difference between a viewer
    // who bounces because they cannot find the part they came for and one who jumps to it.
    // Only the render knows where the sections land, because only the render knows how long
    // each piece of narration turned out to be.
    // The narration of the whole video first (see sg_prefetch_narration): one voice by construction, and a
    // job that cannot get one fails here, in a minute, instead of after twenty minutes of encoding.
    $narration = sg_prefetch_narration($scenes, $dir, $ffmpeg, $ffprobe);
    if ($narration === null) {
        sg_log($dir, 'no neural voice (Gemini/Edge) could narrate the whole video, refusing to render with the Google voice');
        sg_status($dir, 'error', 4, 'Καμία νευρωνική φωνή (Gemini/Edge) δεν ήταν διαθέσιμη: το βίντεο δεν παράγεται με την παλιά φωνή');
        return;
    }

    $chapters = array();
    $elapsed = 0.0;
    $lastChapter = null;

    foreach ($scenes as $i => $scene) {
        $base = $dir . '/scene' . $i;
        $pct = 5 + (int) round(($i / max(1, $n)) * 75);
        sg_status($dir, 'running', $pct, 'Σκηνή ' . ($i + 1) . ' από ' . $n);

        // --- background photo -------------------------------------------------
        $photoTmp = $base . '.src';
        $photoUrl = isset($images[$i]) ? $images[$i] : '';
        $bg = $base . '_bg.jpg';
        $haveBg = false;
        // 1.2x the final frame in both directions, and that 20% margin is exactly the room
        // the crop window has to travel through as the camera drifts.
        $srcW = (int) round(SG_W * 1.2);
        $srcH = (int) round(SG_H * 1.2);
        if ($photoUrl && sg_fetch_to_file($photoUrl, $photoTmp, 45)) {
            $haveBg = sg_render_background($photoTmp, $bg, $srcW, $srcH);
            @unlink($photoTmp);
        }
        if (!$haveBg) {
            sg_log($dir, 'scene ' . $i . ': photo failed (' . $photoUrl . '), using plain background');
            $canvas = imagecreatetruecolor($srcW, $srcH);
            imagefilledrectangle($canvas, 0, 0, $srcW, $srcH, imagecolorallocate($canvas, 6, 45, 34));
            imagejpeg($canvas, $bg, 92);
            imagedestroy($canvas);
        }

        // --- narration --------------------------------------------------------
        // Fetched before the overlay is drawn, because whether we got word timings decides
        // whether the overlay should leave room for them.
        $audio = $base . '.mp3';
        $sceneWords = isset($narration['words'][$i]) ? $narration['words'][$i] : array();
        $engine = $narration['engine'];

        // The CTA keeps its static caption: its narration says "Σμαρτ Γκάρντεν" phonetically
        // so the voice gets the brand right, and those words must never reach the screen.
        // Never in long form: forty scenes of per-word drawtext is a filter graph with
        // thousands of entries, on the host that OOM-kills ffmpeg for far less.
        $sameAsScreen = sg_strip_accents(mb_strtolower(preg_replace('/[^\p{L}\p{N}]+/u', '', (string) $scene['onScreenText']), 'UTF-8'))
                     === sg_strip_accents(mb_strtolower(preg_replace('/[^\p{L}\p{N}]+/u', '', (string) $scene['voiceover']), 'UTF-8'));
        $useWords = !SG_LONG && count($sceneWords) > 0 && empty($scene['captionDisplay']) && !$sameAsScreen;
        $scene['wordMode'] = $useWords;

        // --- text overlay -----------------------------------------------------
        $ov = $base . '_ov.png';
        if (!sg_render_overlay($scene, $ov)) {
            sg_status($dir, 'error', $pct, 'Αποτυχία στη δημιουργία των γραφικών (σκηνή ' . ($i + 1) . ')');
            return;
        }
        $audioDur = ($engine && file_exists($audio)) ? max(sg_duration($ffprobe, $audio), sg_audio_decoded_duration($ffmpeg, $audio)) : 0.0;
        if ($audioDur <= 0.3) {
            // No usable narration: keep the scene on screen for a readable beat instead of
            // dropping it, and carry on silently rather than failing the whole video.
            sg_log($dir, 'scene ' . $i . ': no narration, using silent 3s');
            @unlink($audio);
            $audio = null;
            $sceneDur = 3.0;
        } else {
            // Tail padding trimmed from 0.4s to 0.22s and the ceiling from 15s to 6s: six
            // scenes at 0.4s of dead air each was nearly 2.5s of the budget doing nothing.
            //
            // The 6s ceiling is a Shorts rule and would be a bug in long form, where a
            // scene carries a 420-character paragraph — about 25 seconds of speech. Capping
            // it there would cut the narration off mid-sentence forty times over.
            // No ceiling that is shorter than the narration. The 6-second cap for Shorts cut the
            // voice off in the middle of a word whenever a line ran longer than six seconds,
            // which is the "half words when the picture ends" the owner kept finding. The scene
            // lasts exactly as long as its audio plus a short tail; a line that is too long is
            // fixed by shortening the line (sg_scene_line), never by cutting the sound.
            // 0.35 s after the last word. Measured with 0.22 s the speech reached the picture change
            // on three of five scene boundaries.
            $tail = SG_LONG ? 0.45 : 0.35;
            $sceneDur = max(1.6, $audioDur + $tail);
            if (!SG_LONG && $sceneDur > 10.0) sg_log($dir, 'scene ' . $i . ': long line, ' . round($sceneDur, 1) . 's');
        }
        sg_log($dir, 'scene ' . $i . ': engine=' . ($engine ?: 'none') . ' audio=' . round($audioDur, 2) . 's dur=' . round($sceneDur, 2) . 's');

        // --- encode the scene -------------------------------------------------
        // The photo gets the camera move; the text overlay is composited on top afterwards
        // so it stays sharp and never drifts out of frame.
        //
        // Memory, not speed, is the binding constraint on this host: ffmpeg gets SIGKILLed
        // (exit 137, no stderr at all) by the OOM killer well before `ulimit -v` reports
        // anything, on a different scene each run.
        //
        // The culprit was zoompan, the only filter that rescales every single frame. The
        // camera move here is a crop window drifting across an oversized still instead, which
        // copies pixels rather than resampling them: no OOM, faster, and actually sharper,
        // since the photo is never scaled a second time. The direction rotates per scene so
        // consecutive scenes don't drift the same way.
        $out = $base . '.mp4';
        $panDirection = $i % 4;

        // --- word-by-word caption track ---------------------------------------
        // Each spoken word is its own drawtext, switched on at the moment Edge says it is
        // spoken and left up for the rest of the scene, with the word currently being said
        // picked out in green. Text goes through textfile= rather than text=: Greek copy is
        // full of characters drawtext treats as syntax, and one stray colon would break the
        // whole filter graph.
        $wordChain = 'null';
        if ($useWords) {
            $size = 52;
            $lineHeight = 68;
            $layout = sg_layout_words($sceneWords, $size, SG_W - 150, SG_W / 2, 0, $lineHeight);
            if (count($layout)) {
                $lines = sg_count_word_lines($layout);
                // Centre the block on the same band the static headline used.
                $offsetY = 900 - (int) (($lines - 1) * $lineHeight / 2) - $size;
                $parts = array();
                foreach ($layout as $k => $wd) {
                    $txtFile = $base . '_w' . $k . '.txt';
                    file_put_contents($txtFile, $wd['text']);
                    // y is the top of the glyph box, and that box is measured from the
                    // glyphs actually in the word — so "το", which has neither ascender nor
                    // descender, sat visibly higher than "πέφτει" next to it and the line
                    // came out looking scattered. drawtext exposes `ascent` for the same
                    // rendered glyphs, so subtracting it pins every word to one baseline.
                    $baseline = $wd['y'] + $offsetY + $size;
                    $common = 'fontfile=' . SG_FONT . ':textfile=' . $txtFile
                            . ':x=' . $wd['x'] . ":y='" . $baseline . "-ascent'"
                            . ':fontsize=' . $size . ':borderw=6:bordercolor=black@0.85';
                    $start = sprintf('%.3f', max(0, $wd['start']));
                    $end = sprintf('%.3f', max(0.05, $wd['end']));
                    $parts[] = 'drawtext=' . $common . ":fontcolor=white:enable='gte(t\," . $start . ")'";
                    $parts[] = 'drawtext=' . $common . ":fontcolor=0x6EE7A8:enable='between(t\," . $start . '\,' . $end . ")'";
                }
                $wordChain = implode(',', $parts);
            }
        }

        $buildCmd = function ($moving, $preset) use ($ffmpeg, $sceneDur, $bg, $ov, $audio, $out, $panDirection, $wordChain) {
            // Eased 0..1 progress through the scene, so the drift starts and ends gently.
            $p = '(0.5-0.5*cos(PI*min(t/' . sprintf('%.3f', max(0.1, $sceneDur)) . '\,1)))';
            $mx = '(iw-ow)';
            $my = '(ih-oh)';
            switch ($panDirection) {
                case 0:  $x = $mx . '*' . $p;          $y = $my . '/2'; break;
                case 1:  $x = $mx . '/2';              $y = $my . '*' . $p; break;
                case 2:  $x = $mx . '*(1-' . $p . ')'; $y = $my . '/2'; break;
                default: $x = $mx . '/2';              $y = $my . '*(1-' . $p . ')'; break;
            }
            // Scenes used to butt straight up against each other. A short dip through black
            // at each edge reads as a deliberate beat instead of a jump cut, and because it
            // happens inside the scene's own encode it costs nothing extra and still lets the
            // final stitch run with -c copy.
            $fadeV = 0.18;
            $outV = max(0.0, $sceneDur - $fadeV);

            // The caption fades up and settles from 18px low, rather than appearing all at
            // once fully formed. Slightly after the picture, so the eye lands on the photo
            // first. Needs the overlay as a real 30fps stream: a single repeated frame has
            // nothing for a time-based fade to act on. Matching -framerate on BOTH inputs is
            // what matters — the earlier OOM kills came from looping this at 25fps against a
            // 30fps picture, which made overlay buffer one stream while waiting on the other.
            $fadeT = 0.42;
            $outT = max(0.0, $sceneDur - 0.24);
            $rise = "'18-18*min(t/" . sprintf('%.2f', $fadeT) . "\,1)'";

            $pic = $moving
                ? '[0:v]crop=' . SG_W . ':' . SG_H . ":x='" . $x . "':y='" . $y . "',fps=30"
                : '[0:v]crop=' . SG_W . ':' . SG_H . ',fps=30';
            $pic .= ',fade=t=in:st=0:d=' . sprintf('%.2f', $fadeV)
                  . ',fade=t=out:st=' . sprintf('%.2f', $outV) . ':d=' . sprintf('%.2f', $fadeV) . '[kb]';

            // The overlay is fed as ONE frame in long form, not as a looped 30fps stream.
            //
            // Both inputs looping at 30fps means a twenty-second scene generates 600 frames
            // of picture and 600 of caption, and ffmpeg buffers them to keep the overlay
            // filter fed. Measured across the first long render: scenes under 10s failed
            // their first encode half the time, 10-15s two thirds, and every single scene
            // over 15s was SIGKILLed by the OOM killer — 41 of 47 needed a second attempt,
            // which is why it took seventy minutes rather than thirty-five. The Shorts path
            // never showed it because its scenes are capped at six seconds.
            //
            // eof_action=repeat holds that single frame for the rest of the scene. The cost
            // is the caption's own fade, which a static lower third does not need; the
            // picture still fades at both edges.
            if (SG_LONG) {
                // The caption says which section we are in; after ten seconds it has said it,
                // and leaving it up for the rest of a twenty-second scene buries the picture
                // under permanent furniture — especially once slides are composited above it.
                //
                // It cannot be faded directly: the overlay is a single frame held by
                // eof_action=repeat, and `fade` needs frames over time. So the clean picture
                // is dissolved back OVER the captioned one through a mask that opens on a
                // schedule. `color=white` put through `fade=t=in` is black until CAP_HOLD and
                // white CAP_FADE seconds later — which is exactly the alpha ramp needed, and
                // it costs no extra input and no geq expression to escape.
                $capHold = 10.0;
                $capFade = 1.6;
                $txt = '[1:v]format=rgba[ov]';
                if ($sceneDur > $capHold + $capFade + 0.4) {
                    $vf = $pic . ';' . $txt
                        . ';[kb]split[kbA][kbB]'
                        . ';[kbA][ov]overlay=0:0:eof_action=repeat[cap]'
                        . ';color=white:s=' . SG_W . 'x' . SG_H . ':r=30:d=' . sprintf('%.3f', $sceneDur)
                        . ',fade=t=in:st=' . sprintf('%.2f', $capHold) . ':d=' . sprintf('%.2f', $capFade)
                        . ',format=gray[m]'
                        . ';[kbB][m]alphamerge[clean]'
                        . ';[cap][clean]overlay=0:0[v]';
                } else {
                    // Too short to bother: the caption simply stays for the whole scene.
                    $vf = $pic . ';' . $txt . ';[kb][ov]overlay=0:0:eof_action=repeat[v]';
                }
            } else {
                $txt = '[1:v]format=rgba,fade=t=in:st=0.10:d=' . sprintf('%.2f', $fadeT) . ':alpha=1'
                     . ',fade=t=out:st=' . sprintf('%.2f', $outT) . ':d=0.24:alpha=1[ov]';
                $vf = $pic . ';' . $txt . ';[kb][ov]overlay=0:' . $rise . '[base];[base]' . $wordChain . '[v]';
            }

            $ovInput = SG_LONG
                ? ' -i ' . escapeshellarg($ov)
                : ' -framerate 30 -loop 1 -t ' . sprintf('%.3f', $sceneDur) . ' -i ' . escapeshellarg($ov);

            $cmd = escapeshellarg($ffmpeg) . ' -y -hide_banner -loglevel error'
                 . ' -framerate 30 -loop 1 -t ' . sprintf('%.3f', $sceneDur) . ' -i ' . escapeshellarg($bg)
                 . $ovInput;

            if ($audio) {
                $cmd .= ' -i ' . escapeshellarg($audio)
                     . ' -filter_complex ' . escapeshellarg($vf . ';[2:a]aresample=44100,apad[a]')
                     . ' -map "[v]" -map "[a]"';
            } else {
                $cmd .= ' -f lavfi -t ' . sprintf('%.3f', $sceneDur)
                     . ' -i anullsrc=channel_layout=stereo:sample_rate=44100'
                     . ' -filter_complex ' . escapeshellarg($vf)
                     . ' -map "[v]" -map 2:a';
            }

            // CFR output matters beyond tidiness: TikTok rejects the variable-frame-rate
            // files the browser's MediaRecorder produced, with frame_rate_check_failed.
            return $cmd . ' -t ' . sprintf('%.3f', $sceneDur)
                 . ' -c:v libx264 -preset ' . $preset . ' -crf 23 -pix_fmt yuv420p'
                 . ' -r 30 -fps_mode cfr -g 60 -bf 0 -refs 1 -rc-lookahead 10'
                 . ' -threads 1 -filter_complex_threads 1'
                 . ' -c:a aac -b:a 128k -ar 44100 -ac 2'
                 . ' ' . escapeshellarg($out) . ' 2>&1';
        };

        // A failed encode still leaves a partial mp4 behind, so file size alone is not proof:
        // an earlier multi-threaded malloc failure wrote 100KB of a truncated file. Trust the
        // measured duration, the exit code and ffmpeg's own stderr instead.
        //
        // Retries drop the camera move rather than the encoder preset. A still scene is barely
        // noticeable; dropping to ultrafast tripled the bitrate and made that scene visibly
        // different from its neighbours.
        // The OOM kill is intermittent, not deterministic — the same scene encodes fine on a
        // second run — so the first retry repeats the identical settings rather than giving
        // up the camera move for a transient blip.
        $plans = array(
            array(true,  'veryfast'),
            array(true,  'veryfast'),
            array(false, 'veryfast'),
            array(false, 'ultrafast'),
        );
        $attempt = 0;
        $ok = false;
        $res = '';
        $exitCode = -1;
        $outDur = 0.0;
        while ($attempt < count($plans) && !$ok) {
            $thisCmd = $buildCmd($plans[$attempt][0], $plans[$attempt][1]);
            $lines = array();
            @exec($thisCmd, $lines, $exitCode);
            $res = trim(implode("\n", $lines));
            // Exit code plus measured duration, and deliberately NOT a scan of stderr for
            // the word "error": Edge TTS occasionally returns an mp3 with one malformed
            // frame, and ffmpeg logs "Error while decoding" while skipping it and producing
            // a perfectly good full-length scene. A genuinely failed encode always shows up
            // as a non-zero exit or a short file.
            $outDur = file_exists($out) ? sg_duration($ffprobe, $out) : 0.0;
            $ok = ($exitCode === 0 && $outDur >= $sceneDur - 0.35);
            if (!$ok) {
                sg_log($dir, 'scene ' . $i . ' attempt ' . ($attempt + 1) . ' failed: exit=' . $exitCode
                    . ' dur=' . round($outDur, 2) . '/' . round($sceneDur, 2)
                    . ' bg=' . (file_exists($bg) ? filesize($bg) : 'MISSING')
                    . ' ov=' . (file_exists($ov) ? filesize($ov) : 'MISSING')
                    . ' stderr=' . ($res === '' ? '(empty)' : $res));
                @unlink($out);
            }
            $attempt++;
        }

        if (!$ok) {
            sg_status($dir, 'error', $pct, 'Αποτυχία κωδικοποίησης στη σκηνή ' . ($i + 1),
                array('detail' => 'exit=' . $exitCode . ' ' . $res));
            sg_notify_failure('SmartGarden: το βίντεο δεν βγήκε', array(
                'Το άρθρο δημοσιεύτηκε αλλά το βίντεο απέτυχε.',
                '',
                'Άρθρο: ' . ($job['article']['slug'] ?? '?'),
                'Σκηνή:  ' . ($i + 1) . ' από ' . $n,
                'Exit:   ' . $exitCode,
                'ffmpeg: ' . ($res === '' ? '(καμία έξοδος — πιθανό OOM kill)' : $res),
                '',
                'Κατάσταση όλων των render:',
                'https://smartgarden.gr/video-render.php?action=jobs&key=smartgarden_cron_x7K9pQ2026',
            ));
            return;
        }
        if ($res !== '') sg_log($dir, 'scene ' . $i . ' ffmpeg: ' . $res);

        // Recorded from the measured output, not the requested duration: concat -c copy
        // keeps exactly what each scene encoder produced, and a chapter mark that drifts
        // from the picture is worse than no chapter at all.
        if (SG_LONG) {
            $label = trim((string) ($scene['onScreenText'] ?? ''));
            if ($label !== '' && $label !== $lastChapter) {
                $chapters[] = array('at' => $elapsed, 'label' => $label);
                $lastChapter = $label;
            }
            $elapsed += $outDur > 0 ? $outDur : $sceneDur;
        }

        $sceneFiles[] = $out;
        @unlink($bg);
        @unlink($ov);
    }

    // --- stitch ---------------------------------------------------------------
    sg_status($dir, 'running', 85, 'Ένωση σκηνών');
    $listFile = $dir . '/concat.txt';
    $lines = '';
    foreach ($sceneFiles as $f) $lines .= "file '" . str_replace("'", "'\\''", $f) . "'\n";
    file_put_contents($listFile, $lines);

    $final = $dir . '/video.mp4';
    $cmd = escapeshellarg($ffmpeg) . ' -y -hide_banner -loglevel error -f concat -safe 0 -i '
         . escapeshellarg($listFile) . ' -c copy -movflags +faststart ' . escapeshellarg($final) . ' 2>&1';
    $res = sg_sh($cmd);

    if (!file_exists($final) || filesize($final) < 20000) {
        sg_log($dir, 'concat FAILED: ' . trim((string) $res));
        sg_status($dir, 'error', 85, 'Αποτυχία ένωσης των σκηνών', array('detail' => trim((string) $res)));
        sg_notify_failure('SmartGarden: το βίντεο δεν βγήκε', array(
            'Οι σκηνές βγήκαν αλλά η ένωσή τους απέτυχε.',
            '',
            'Άρθρο: ' . ($job['article']['slug'] ?? '?'),
            'ffmpeg: ' . trim((string) $res),
        ));
        return;
    }

    foreach ($sceneFiles as $f) @unlink($f);
    @unlink($listFile);

    // --- music bed ------------------------------------------------------------
    // Optional: any mp3 dropped into public/audio/ becomes a backing track. Tracks are
    // picked per article rather than at random, so re-rendering the same article gives the
    // same video, and consecutive articles don't land on the same track.
    //
    // Mixed in as a separate pass over the finished file with -c:v copy, so adding music
    // costs one audio encode rather than redoing every scene. normalize=0 on amix matters:
    // without it amix halves both inputs and the narration drops with the music.
    $musicDir = __DIR__ . '/audio';
    $tracks = array_values(array_filter((array) glob($musicDir . '/*.mp3'), 'is_file'));
    if (count($tracks)) {
        sort($tracks);
        $seed = 0;
        $slug = (string) ($job['article']['slug'] ?? '');
        for ($k = 0; $k < strlen($slug); $k++) $seed += ord($slug[$k]);
        $track = $tracks[$seed % count($tracks)];

        $withMusic = $dir . '/video_music.mp4';
        $total = sg_duration($ffprobe, $final);
        $musicOut = max(0.5, $total - 1.6);

        // These tracks are about thirty seconds each. Looping one of them under a
        // twenty-second Short is unnoticeable; looping it under a fifteen-minute episode
        // plays the same thirty seconds thirty times, which is worse than no music at all.
        // Long form gets the whole library in a rotation instead, and quieter: fifteen
        // minutes of bed at 0.20 fights the narration in a way twenty seconds never did.
        $musicInput = ' -stream_loop -1 -i ' . escapeshellarg($track);
        $bedVolume = '0.20';
        if (SG_LONG && count($tracks) > 1) {
            $rotation = array_merge(array_slice($tracks, $seed % count($tracks)), array_slice($tracks, 0, $seed % count($tracks)));
            // -stream_loop does NOT loop a concat-demuxer input: the list plays once and the bed
            // simply stops. The whole library is ~655s, so every episode longer than 10:55 lost its
            // music at that point (all three 'tap water' renders did). Repeat the rotation in the
            // playlist itself until it comfortably outlasts the video; -shortest trims the excess.
            $libSecs = 0.0;
            foreach ($rotation as $t) $libSecs += max(1.0, sg_duration($ffprobe, $t));
            $reps = max(1, (int) ceil(($total + 10.0) / max(1.0, $libSecs)));
            $playlist = $dir . '/music.txt';
            $plLines = '';
            for ($rep = 0; $rep < $reps; $rep++)
                foreach ($rotation as $t) $plLines .= "file '" . str_replace("'", "'\\''", $t) . "'\n";
            file_put_contents($playlist, $plLines);
            $musicInput = ' -f concat -safe 0 -i ' . escapeshellarg($playlist);
            $bedVolume = '0.13';
            sg_log($dir, 'music: rotation of ' . count($rotation) . ' tracks at ' . $bedVolume);
        }

        // aresample is explicit here because the concat demuxer hands over whatever the
        // first file's rate happens to be and the rest are assumed to match.
        $bed = '[1:a]aresample=44100,volume=' . $bedVolume
             . ',afade=t=in:st=0:d=1.2'
             . ',afade=t=out:st=' . sprintf('%.2f', $musicOut) . ':d=1.6[bed]';
        $mix = '[0:a][bed]amix=inputs=2:duration=first:normalize=0[a]';

        // Single-threaded like the scene encodes: without it this pass was OOM-killed on the 96-CPU
        // host (basil, 2026-10-13, three renders in four), taking the worker with it, so the job sat
        // at "Ένωση σκηνών" forever with a finished video.mp4 and no error anywhere.
        $mcmd = escapeshellarg($ffmpeg) . ' -y -hide_banner -loglevel error'
              . ' -i ' . escapeshellarg($final)
              . $musicInput
              . ' -filter_complex ' . escapeshellarg($bed . ';' . $mix)
              . ' -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 128k -ar 44100 -ac 2'
              . ' -shortest -movflags +faststart -threads 1 -filter_complex_threads 1 ' . escapeshellarg($withMusic) . ' 2>&1';

        $mres = trim((string) sg_sh($mcmd));
        $mdur = file_exists($withMusic) ? sg_duration($ffprobe, $withMusic) : 0.0;
        if ($mdur >= $total - 0.5) {
            @unlink($final);
            @rename($withMusic, $final);
            sg_log($dir, 'music: ' . basename($track) . ' mixed in');
        } else {
            // Best-effort: a video with no music beats no video at all.
            @unlink($withMusic);
            sg_log($dir, 'music FAILED (' . basename($track) . '), keeping narration only: ' . $mres);
        }
    }

    $duration = sg_duration($ffprobe, $final);
    sg_log($dir, 'done: ' . filesize($final) . ' bytes, ' . round($duration, 2) . 's');

    // Greek TTS speaks at about 17 characters a second, and that number is stable enough
    // to audit the render with. A rate far above it means narration went missing: scenes
    // that fell back to the Google voice used to be truncated, and one 910-second video
    // came out at 581 with sentences stopping mid-clause — no error anywhere, status
    // 'done', file plays. Duration alone looks plausible either way, so this ratio is the
    // only signal there is. Reported rather than fatal: a short video still beats none.
    $spokenChars = 0;
    foreach ($scenes as $sc) $spokenChars += mb_strlen((string) ($sc['voiceover'] ?? ''), 'UTF-8');
    $charRate = $duration > 0 ? $spokenChars / $duration : 0;
    // 22 was too loose: a 2026-09-23 render came back at 735.2s (20.8 chars/sec) against
    // a confirmed-good 902.1s (17.0) for the identical script -- a render that would have
    // published with missing narration and never tripped this check. 19.5 gives ~15%
    // headroom over the observed 16.8-17.0 baseline and would have caught it.
    $narrationOk = $charRate > 0 && $charRate < 19.5;
    sg_log($dir, sprintf('narration: %d chars in %.1fs = %.1f chars/sec%s',
        $spokenChars, $duration, $charRate, $narrationOk ? '' : '  *** TOO FAST — NARRATION LOST ***'));
    if (!$narrationOk) {
        sg_notify_failure('Το βίντεο βγήκε με κομμένη αφήγηση', array(
            'Job: ' . basename($dir),
            sprintf('Ρυθμός: %.1f χαρακτήρες/δευτ — το φυσιολογικό είναι ~17.', $charRate),
            sprintf('Διάρκεια: %.0f δευτ. Με κανονικό ρυθμό θα ήταν %.0f δευτ.', $duration, $spokenChars / 17),
            'Πιθανή αιτία: σκηνές που έπεσαν στο εφεδρικό TTS και κόπηκαν.',
        ));
    }

    $publish = !empty($job['autoPublish']) ? sg_publish($job, $dir, basename($dir), $chapters, $duration, $final) : null;

    $videoBytes = filesize($final);

    sg_status($dir, 'done', 100, 'Το βίντεο είναι έτοιμο', array(
        'video' => $final,
        'bytes' => $videoBytes,
        'duration' => round($duration, 2),
        'scenes' => $n,
        'publish' => $publish,
    ));

    // Everything except the finished video is dead weight from this point on, and waiting
    // for the next job to clear it is what let the account reach 140% of its 1 GB quota
    // and get suspended. Freed now, while we are certain the render succeeded.
    $freed = sg_strip_intermediates($dir, $final);
    sg_log($dir, 'freed ' . round($freed / 1048576, 1) . 'MB of intermediates; kept '
                . round($videoBytes / 1048576, 1) . 'MB of video. video-jobs at '
                . round(sg_dirsize(dirname($dir)) / 1048576, 1) . 'MB, account at '
                . round(sg_dirsize(dirname(dirname($dir))) / 1048576, 1)
                . 'MB of ' . SG_ACCOUNT_QUOTA_MB . 'MB.');
}

/** POST a JSON body to one of our own endpoints and decode the reply. */
function sg_post_json($url, $payload, $timeout = 180, $extraHeaders = array()) {
    $ch = curl_init($url);
    curl_setopt_array($ch, array(
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_POST => true,
        CURLOPT_TIMEOUT => $timeout,
        CURLOPT_HTTPHEADER => array_merge(array('Content-Type: application/json'), $extraHeaders),
        CURLOPT_POSTFIELDS => json_encode($payload, JSON_UNESCAPED_UNICODE),
    ));
    $body = curl_exec($ch);
    $status = curl_getinfo($ch, CURLINFO_HTTP_CODE);
    $err = curl_error($ch);
    curl_close($ch);
    return array('http' => $status, 'body' => json_decode((string) $body, true) ?: (string) $body, 'curl_error' => $err);
}

/**
 * Hand the finished video to YouTube and TikTok.
 *
 * Runs here rather than back in cron-publish.php because the render takes a couple of
 * minutes and the cron request is long gone by then. Both are best-effort: a failed upload
 * is recorded in the job status and never throws away a video that rendered fine.
 *
 * YouTube gets the job id and reads the file off disk (a 15MB mp4 as base64 JSON would
 * exceed post_max_size); TikTok is handed the job's own file URL, which it fetches itself.
 */
/**
 * Format chapter marks the way YouTube parses them out of a description.
 *
 * Its rules, and all three have to hold or the whole list is ignored rather than partly
 * applied: the first mark is at 0:00, there are at least three, and none is shorter than
 * ten seconds. Sections that came out too short are folded into the one before them, which
 * is also the right editorial answer — a chapter worth eight seconds is not a chapter.
 */
function sg_format_chapters($chapters, $total) {
    if (!is_array($chapters) || count($chapters) < 3) return '';

    $kept = array();
    foreach ($chapters as $c) {
        $at = (float) $c['at'];
        if (!count($kept)) {
            // The first one is pinned to zero: YouTube requires it, and the title card is
            // always the opening scene anyway.
            $kept[] = array('at' => 0.0, 'label' => $c['label']);
            continue;
        }
        if ($at - $kept[count($kept) - 1]['at'] < 10.0) continue;
        $kept[] = array('at' => $at, 'label' => $c['label']);
    }
    // The last one needs ten seconds of video after it too.
    while (count($kept) > 3 && $total - $kept[count($kept) - 1]['at'] < 10.0) array_pop($kept);
    if (count($kept) < 3) return '';

    $lines = array();
    foreach ($kept as $c) {
        $s = (int) floor($c['at']);
        $stamp = $s >= 3600
            ? sprintf('%d:%02d:%02d', (int) floor($s / 3600), (int) floor(($s % 3600) / 60), $s % 60)
            : sprintf('%d:%02d', (int) floor($s / 60), $s % 60);
        $label = trim(preg_replace('/\s+/u', ' ', $c['label']));
        $lines[] = $stamp . ' ' . mb_substr($label, 0, 90, 'UTF-8');
    }
    return implode("\n", $lines);
}

/**
 * $duration and $final are parameters, and that is the whole point.
 *
 * They were neither — the visibility gate below read them straight out of thin air, and PHP
 * functions do not inherit their caller's scope. So $duration was null on every call,
 * null >= 15 is false, @filesize(null) is false, and the gate that was supposed to let a
 * good render go public could never pass: two of two videos rendered under it went up
 * private with every check failing, including the checks they plainly met at 26.82s and
 * 10.5MB. The email even said which ones failed, which is how it was found.
 */
function sg_publish($job, $dir, $jobId, $chapters = array(), $duration = 0.0, $final = '') {
    // Kill switch, see notify.php. Returns before anything is uploaded or alerted on.
    if (!SG_VIDEO_AUTOPUBLISH) {
        sg_log($dir, 'publish: skipped (SG_VIDEO_AUTOPUBLISH is off)');
        return array('youtube' => array('ok' => false, 'error' => 'Αυτόματη δημοσίευση κλειστή'),
                     'tiktok' => array('ok' => false, 'error' => 'Αυτόματη δημοσίευση κλειστή'), 'skipped' => true);
    }
    // Held for review (notify.php): the video stays on the server until it has been watched.
    if (SG_VIDEO_HOLD_FOR_REVIEW) {
        sg_log($dir, 'publish: held for review (SG_VIDEO_HOLD_FOR_REVIEW)');
        require_once __DIR__ . '/notify.php';
        $holdLines = array(
            'Job: ' . $jobId,
            'Διάρκεια: ' . round($duration, 1) . 's',
            'Δεν ανέβηκε πουθενά. Άνοιξε συνεδρία με τον Claude για να το δει και να το ανεβάσει.',
        );
        // TikTok's inbox (draft) upload has no caption field at all, so a draft always arrives as
        // "Χωρίς περιγραφή" and the caption has to be typed in the app. Ready to paste:
        $ttCaption = isset($job['script']['tiktokCaption']) ? trim((string) $job['script']['tiktokCaption']) : '';
        if ($ttCaption !== '') {
            $holdLines[] = '';
            $holdLines[] = 'Περιγραφή για το TikTok (επικόλλησέ την όταν πατάς Post):';
            $holdLines[] = $ttCaption;
        }
        sg_notify_failure('Νέο βίντεο έτοιμο — περιμένει έλεγχο πριν ανέβει', $holdLines);
        return array('youtube' => array('ok' => false, 'error' => 'Σε αναμονή ελέγχου'),
                     'tiktok' => array('ok' => false, 'error' => 'Σε αναμονή ελέγχου'), 'skipped' => true, 'held' => true);
    }
    $key = $job['key'];
    $script = $job['script'];
    $article = $job['article'];
    $result = array();

    // Public, but only for a render that looks like the ones we have watched.
    //
    // Uploads were private and waiting on a person because on 2026-09-12 a broken
    // 9-minute render with dead air went public. That render would have failed every one
    // of these checks, and a video nobody can see earns nothing: the one public Short on
    // this channel has 277 views, the private ones have zero between them.
    $checks = array();
    // A long-form episode is judged by a different ruler. Under three minutes YouTube may
    // still file a video as a Short, which would put it back in the pool this format exists
    // to leave — so that, not sixty seconds, is the floor here.
    $checks['διάρκεια'] = SG_LONG
        ? ($duration >= 180 && $duration <= 3600)
        : ($duration >= 15 && $duration <= 60);
    $checks['μέγεθος'] = (@filesize($final) > (SG_LONG ? 8000000 : 1000000));
    $checks['σκηνές'] = (count($script['scenes']) >= (SG_LONG ? 10 : 4));
    $failed = array_keys(array_filter($checks, function ($ok) { return !$ok; }));
    // Owner's rule (2026-10-13): nothing goes public unwatched. Automatic uploads are always private;
    // the owner (or a manual, inspected upload) makes a video public after looking at it.
    $gateSays = 'private';
    // An explicit override wins, but never upward: a render that failed its checks cannot be
    // talked into going public by a query parameter. It exists so a verification upload can
    // be pinned private while the gate still reports what it would have decided.
    $override = isset($job['privacyOverride']) ? $job['privacyOverride'] : null;
    $visibility = ($override && !($gateSays === 'private' && $override === 'public')) ? $override : $gateSays;
    sg_log($dir, 'visibility: ' . $visibility
        . ($override ? ' (override, gate said ' . $gateSays . ')' : '')
        . (count($failed) ? ' (απέτυχε: ' . implode(', ', $failed) . ')' : ''));

    if (count($failed)) {
        require_once __DIR__ . '/notify.php';
        sg_notify_failure('Το βίντεο ανέβηκε private — δεν πέρασε τους ελέγχους', array(
            'Job: ' . $jobId,
            'Απέτυχε: ' . implode(', ', $failed),
            'Διάρκεια: ' . $duration . 's',
            'Δες το στο YouTube Studio πριν το κάνεις public.',
        ));
    }

    $description = $script['youtubeDescription'];
    if (SG_LONG) {
        $marks = sg_format_chapters($chapters, $duration);
        if ($marks !== '') {
            $description .= "\n\nΠεριεχόμενα:\n" . $marks;
            // Parenthesised deliberately: PHP 8 gives + higher precedence than . while PHP 7
            // treats them as equal and left-associative, so without these the same line is a
            // correct count on one version and a string-plus-int on the other.
            sg_log($dir, 'chapters: ' . (substr_count($marks, "\n") + 1) . ' marks');
        } else {
            sg_log($dir, 'chapters: none usable');
        }
    }

    $yt = sg_post_json('https://smartgarden.gr/youtube-publish.php', array(
        'job' => $jobId,
        'key' => $key,
        'title' => $script['youtubeTitle'],
        'description' => $description,
        'privacyStatus' => $visibility,
        // Without this the uploader appends #Shorts to every description, which is exactly
        // the wrong instruction for a twelve-minute video: the whole point of the format is
        // to earn watch hours rather than Shorts views.
        'isShort' => !SG_LONG,
    ), 180, array('X-Internal: ' . sg_internal_secret()));
    $result['youtube'] = array(
        'ok' => !empty($yt['body']['success']),
        'videoId' => isset($yt['body']['videoId']) ? $yt['body']['videoId'] : null,
        'error' => isset($yt['body']['error']) ? $yt['body']['error'] : null,
        // youtube-publish.php reports whether thumbnails.set was accepted; dropping it here
        // meant the only way to find out was to open Studio, and a private video serves no
        // thumbnail over i.ytimg.com to check against.
        'thumbnail' => isset($yt['body']['thumbnail']) ? $yt['body']['thumbnail'] : null,
    );
    sg_log($dir, 'youtube: ' . json_encode($result['youtube'], JSON_UNESCAPED_UNICODE));

    // A 'public' request that YouTube quietly stored as something else is the exact
    // failure mode the visibility gate above was built to prevent — a good render that
    // nobody can see, only this time silent instead of loud. It has to be checked here:
    // youtube-publish.php's own 200/success response does not mean the request was honoured.
    $ytActual = $yt['body']['privacyStatusActual'] ?? null;
    if ($result['youtube']['ok'] && $visibility === 'public' && $ytActual && $ytActual !== 'public') {
        sg_log($dir, 'privacy mismatch: asked public, YouTube stored ' . $ytActual);
        require_once __DIR__ . '/notify.php';
        sg_notify_failure('Το βίντεο ζητήθηκε public αλλά η YouTube το κράτησε ' . $ytActual, array(
            'Job: ' . $jobId,
            'Video ID: ' . $result['youtube']['videoId'],
            'Πέρασε όλους τους ελέγχους ποιότητας — δεν είναι θέμα του render.',
            'Πιθανός λόγος: περιορισμός καναλιού/λογαριασμού, όχι bug στο script.',
            'Δες το στο YouTube Studio.',
        ));
    }

    // TikTok gets Shorts only. A twelve-minute landscape episode is the wrong shape for the
    // platform, and Greece is not in the Creator Rewards Program's country list anyway, so
    // there is nothing there for a long video to earn.
    if (SG_LONG) {
        $result['tiktok'] = array('ok' => false, 'error' => 'Παραλείπεται στα μεγάλα βίντεο');
        sg_log($dir, 'tiktok: skipped (long form)');
    } else {
        $tt = sg_post_json('https://smartgarden.gr/tiktok-publish.php', array(
            'videoUrl' => 'https://smartgarden.gr/video-render.php?action=file&job=' . $jobId . '&key=' . rawurlencode($key),
            'caption' => $script['tiktokCaption'],
            'title' => $script['youtubeTitle'],
            'articleId' => $article['id'],
        ), 180, array('X-Internal: ' . sg_internal_secret()));
        $result['tiktok'] = array(
            'ok' => !empty($tt['body']['success']),
            'error' => isset($tt['body']['error']) ? $tt['body']['error'] : null,
        );
        sg_log($dir, 'tiktok: ' . json_encode($result['tiktok'], JSON_UNESCAPED_UNICODE));
    }

    // TikTok used to be left out of the alerts because it failed every day on purpose while the
    // production app was in review. The app was approved on 2026-09-23 and the production account
    // was connected on 2026-10-12, so a failure now means something real: an expired login, or the
    // creator inbox is full of drafts that were never posted or deleted. A long-form video is
    // skipped on purpose and is not a failure. notify.php already limits this to one mail per
    // subject per 12 hours.
    if (!SG_LONG && !$result['tiktok']['ok']) {
        sg_notify_failure('SmartGarden: το βίντεο δεν ανέβηκε στο TikTok', array(
            'Το βίντεο ανέβηκε κανονικά στο YouTube, αλλά το TikTok δεν το δέχτηκε.',
            '',
            'Άρθρο: ' . ($article['slug'] ?? '?'),
            'Σφάλμα: ' . ($result['tiktok']['error'] ?? '(άγνωστο)'),
            '',
            'Πιθανές αιτίες:',
            '- Έληξε η σύνδεση: ξανά https://smartgarden.gr/tiktok-auth-login.php',
            '- Γέμισε η ουρά των πρόχειρων: άνοιξε το TikTok και ανέβασε ή σβήσε τα πρόχειρα.',
            '- Το TikTok απέρριψε το αρχείο: δες το λόγο στο tiktok-check-status.php.',
        ));
    }

    if (!$result['youtube']['ok']) {
        sg_notify_failure('SmartGarden: το βίντεο δεν ανέβηκε στο YouTube', array(
            'Το βίντεο δημιουργήθηκε κανονικά αλλά το ανέβασμα απέτυχε.',
            '',
            'Άρθρο: ' . ($article['slug'] ?? '?'),
            'Σφάλμα: ' . ($result['youtube']['error'] ?? '(άγνωστο)'),
            '',
            'Συνήθης αιτία: έληξε το refresh token του Google.',
            'Επανασύνδεση: https://smartgarden.gr/youtube-auth-login.php',
        ));
    }

    return $result;
}
