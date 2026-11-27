<?php
/**
 * SmartGarden.gr - Utility: edit the TEXT of an already-uploaded video on the channel.
 * Two actions, both idempotent:
 *   describe  POST { videoId, action: "describe", insert: "<paragraph>", marker: "<text that proves it is already there>" }
 *             Adds ONE paragraph to the description (after its first two paragraphs, or at the end when it has fewer than three)
 *             and sends the rest of the snippet back unchanged, because videos.update on the snippet part replaces the whole snippet
 *             (title, categoryId, tags, languages would be reset otherwise). Does nothing when the description already contains the marker.
 *   comment   POST { videoId, action: "comment", text: "<comment>" }
 *             Posts a top-level comment as the channel. Does nothing when the channel already has a top-level comment with that exact text.
 *             The API cannot PIN a comment; pinning is one click in YouTube Studio / on the watch page.
 *
 * Same protection as youtube-set-status.php: the cron key AND the server-only X-YT-Admin secret (the cron key is in a public repository).
 * Needs the youtube.force-ssl scope the owner granted on 2026-10-19. Only the owner's explicit word per change makes it right to call this.
 */
header('Content-Type: application/json; charset=utf-8');
set_time_limit(60);

$VALID_KEYS = array('smartgarden_cron_x7K9pQ2026', 'smartgarden_cron_secret_2026');
$given = isset($_SERVER['HTTP_X_CRON_KEY']) ? $_SERVER['HTTP_X_CRON_KEY'] : (isset($_GET['key']) ? $_GET['key'] : '');
if (!in_array($given, $VALID_KEYS, true)) {
    http_response_code(401);
    echo json_encode(array('success' => false, 'error' => 'Unauthorized'));
    exit;
}
$adminSecretFile = dirname(__DIR__) . '/yt_admin_secret.txt';
$adminSecret = is_file($adminSecretFile) ? trim((string) @file_get_contents($adminSecretFile)) : '';
$adminGiven = isset($_SERVER['HTTP_X_YT_ADMIN']) ? (string) $_SERVER['HTTP_X_YT_ADMIN'] : '';
if ($adminSecret === '' || !hash_equals($adminSecret, $adminGiven)) {
    http_response_code(403);
    echo json_encode(array('success' => false, 'error' => 'Forbidden'));
    exit;
}
if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    http_response_code(405);
    echo json_encode(array('success' => false, 'error' => 'Method not allowed'));
    exit;
}

$clientId = getenv('YOUTUBE_CLIENT_ID') ?: '';
$clientSecret = getenv('YOUTUBE_CLIENT_SECRET') ?: '';
$tokens = json_decode((string) @file_get_contents(__DIR__ . '/youtube_tokens.json'), true);
if (!$clientId || !$clientSecret || empty($tokens['refresh_token'])) {
    http_response_code(400);
    echo json_encode(array('success' => false, 'error' => 'YouTube not connected yet.'));
    exit;
}

function yt_len($s) { return function_exists('mb_strlen') ? mb_strlen($s, 'UTF-8') : strlen($s); }

function yt_call($method, $url, $token, $payload = null) {
    $ch = curl_init($url);
    $headers = array('Authorization: Bearer ' . $token);
    $opts = array(CURLOPT_RETURNTRANSFER => true, CURLOPT_TIMEOUT => 30, CURLOPT_CUSTOMREQUEST => $method);
    if ($payload !== null) {
        $headers[] = 'Content-Type: application/json; charset=UTF-8';
        $opts[CURLOPT_POSTFIELDS] = json_encode($payload, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    }
    $opts[CURLOPT_HTTPHEADER] = $headers;
    curl_setopt_array($ch, $opts);
    $raw = (string) curl_exec($ch);
    $code = (int) curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);
    return array($code, json_decode($raw, true), $raw);
}

$refreshCh = curl_init('https://oauth2.googleapis.com/token');
curl_setopt_array($refreshCh, array(
    CURLOPT_RETURNTRANSFER => true, CURLOPT_POST => true, CURLOPT_TIMEOUT => 30,
    CURLOPT_POSTFIELDS => http_build_query(array(
        'client_id' => $clientId, 'client_secret' => $clientSecret,
        'refresh_token' => $tokens['refresh_token'], 'grant_type' => 'refresh_token',
    )),
));
$rr = json_decode((string) curl_exec($refreshCh), true);
curl_close($refreshCh);
$accessToken = isset($rr['access_token']) ? $rr['access_token'] : null;
if (!$accessToken) {
    http_response_code(502);
    echo json_encode(array('success' => false, 'error' => 'Failed to refresh YouTube access token'));
    exit;
}

$body = json_decode((string) file_get_contents('php://input'), true);
$videoId = isset($body['videoId']) ? (string) $body['videoId'] : '';
$action = isset($body['action']) ? (string) $body['action'] : '';
if (!preg_match('/^[A-Za-z0-9_-]{6,20}$/', $videoId) || !in_array($action, array('describe', 'comment'), true)) {
    http_response_code(400);
    echo json_encode(array('success' => false, 'error' => 'videoId malformed or action not describe/comment'));
    exit;
}

if ($action === 'describe') {
    $insert = isset($body['insert']) ? trim((string) $body['insert']) : '';
    $marker = isset($body['marker']) ? (string) $body['marker'] : '';
    if ($insert === '' || $marker === '' || yt_len($insert) > 800) {
        http_response_code(400);
        echo json_encode(array('success' => false, 'error' => 'insert (max 800 chars) and marker are required'));
        exit;
    }
    list($code, $cur, $raw) = yt_call('GET', 'https://www.googleapis.com/youtube/v3/videos?part=snippet&id=' . rawurlencode($videoId), $accessToken);
    if ($code < 200 || $code >= 300 || empty($cur['items'][0]['snippet'])) {
        http_response_code(404);
        echo json_encode(array('success' => false, 'error' => 'Video not found on this channel (or its snippet could not be read)', 'videoId' => $videoId));
        exit;
    }
    $sn = $cur['items'][0]['snippet'];
    $desc = isset($sn['description']) ? (string) $sn['description'] : '';
    if (strpos($desc, $marker) !== false) {
        echo json_encode(array('success' => true, 'videoId' => $videoId, 'changed' => false, 'reason' => 'marker already in the description'));
        exit;
    }
    $desc = str_replace("\r\n", "\n", $desc);
    $paras = explode("\n\n", $desc);
    if (count($paras) >= 3) {
        array_splice($paras, 2, 0, array($insert));
    } else {
        $paras[] = $insert;
    }
    $newDesc = implode("\n\n", $paras);
    // videos.update on the snippet part needs title + categoryId and drops everything left out, so send back what was read.
    $keep = array('title' => $sn['title'], 'categoryId' => $sn['categoryId'], 'description' => $newDesc);
    foreach (array('tags', 'defaultLanguage', 'defaultAudioLanguage') as $f) {
        if (isset($sn[$f])) $keep[$f] = $sn[$f];
    }
    list($ucode, $upd, $uraw) = yt_call('PUT', 'https://www.googleapis.com/youtube/v3/videos?part=snippet', $accessToken, array('id' => $videoId, 'snippet' => $keep));
    if ($ucode < 200 || $ucode >= 300) {
        http_response_code(500);
        echo json_encode(array('success' => false, 'error' => 'YouTube update failed', 'httpCode' => $ucode, 'details' => isset($upd['error']['message']) ? $upd['error']['message'] : substr($uraw, 0, 300)));
        exit;
    }
    echo json_encode(array(
        'success' => true, 'videoId' => $videoId, 'changed' => true,
        'titleKept' => isset($upd['snippet']['title']) && $upd['snippet']['title'] === $sn['title'],
        'tagsKept' => count(isset($upd['snippet']['tags']) ? $upd['snippet']['tags'] : array()) === count(isset($sn['tags']) ? $sn['tags'] : array()),
        'descriptionChars' => yt_len(isset($upd['snippet']['description']) ? $upd['snippet']['description'] : ''),
    ));
    exit;
}

// action === 'comment'
$text = isset($body['text']) ? trim((string) $body['text']) : '';
if ($text === '' || yt_len($text) > 2000) {
    http_response_code(400);
    echo json_encode(array('success' => false, 'error' => 'text is required (max 2000 chars)'));
    exit;
}
list($mcode, $mine, $mraw) = yt_call('GET', 'https://www.googleapis.com/youtube/v3/channels?part=id&mine=true', $accessToken);
$myChannelId = isset($mine['items'][0]['id']) ? $mine['items'][0]['id'] : '';
list($lcode, $threads, $lraw) = yt_call('GET', 'https://www.googleapis.com/youtube/v3/commentThreads?part=snippet&maxResults=100&order=time&textFormat=plainText&videoId=' . rawurlencode($videoId), $accessToken);
if ($lcode >= 200 && $lcode < 300 && !empty($threads['items'])) {
    foreach ($threads['items'] as $t) {
        $c = isset($t['snippet']['topLevelComment']['snippet']) ? $t['snippet']['topLevelComment']['snippet'] : array();
        $authorId = isset($c['authorChannelId']['value']) ? $c['authorChannelId']['value'] : '';
        if ($myChannelId !== '' && $authorId === $myChannelId && trim((string) (isset($c['textOriginal']) ? $c['textOriginal'] : '')) === $text) {
            echo json_encode(array('success' => true, 'videoId' => $videoId, 'changed' => false, 'reason' => 'the channel already posted this comment', 'commentId' => $t['id']));
            exit;
        }
    }
}
list($ccode, $created, $craw) = yt_call('POST', 'https://www.googleapis.com/youtube/v3/commentThreads?part=snippet', $accessToken, array(
    'snippet' => array('videoId' => $videoId, 'topLevelComment' => array('snippet' => array('textOriginal' => $text))),
));
if ($ccode < 200 || $ccode >= 300) {
    http_response_code(500);
    echo json_encode(array('success' => false, 'error' => 'YouTube comment failed', 'httpCode' => $ccode, 'details' => isset($created['error']['message']) ? $created['error']['message'] : substr($craw, 0, 300)));
    exit;
}
echo json_encode(array('success' => true, 'videoId' => $videoId, 'changed' => true, 'commentId' => isset($created['id']) ? $created['id'] : null));
