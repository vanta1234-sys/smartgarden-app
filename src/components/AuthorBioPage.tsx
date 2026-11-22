import React, { useEffect } from 'react';
import { sizedImage } from '../utils/imageSize';
import { pageTitle, metaDescription } from '../utils/seoTitle';
import { ArrowLeft, BookOpen, Sparkles, ShieldCheck } from 'lucide-react';
import { ArticleItem } from '../types';

interface AuthorBioPageProps {
  articles: ArticleItem[];
  onOpenArticle: (article: ArticleItem) => void;
  onBack: () => void;
}

// The byline on every article is the site's editorial team, not a person: nobody here
// claims a degree, a title or years of experience. The page says plainly how the guides
// are made. Keep it in step with public/static-meta.php (title/description for crawlers).
// The URL stays /syntaktis because it is indexed, in the sitemap and linked from every article.
const TEAM_NAME = 'Ομάδα SmartGarden';
const TEAM_ROLE = 'Συντακτική ομάδα';
const TEAM_INTRO = `Το SmartGarden.gr είναι ένα ανεξάρτητο ελληνικό site κηπουρικής για μπαλκόνι, γλάστρα και μικρό κήπο. Οι οδηγοί γράφονται για το ελληνικό κλίμα και ξεκινούν από πρακτικές ερωτήσεις: τι φυτεύω τώρα, γιατί κιτρινίζει αυτό το φυτό, πότε το ποτίζω.`;
const TEAM_HOW = `Τα άρθρα γράφονται με τη βοήθεια εργαλείων τεχνητής νοημοσύνης και ελέγχονται πριν δημοσιευθούν. Δεν υπογράφονται από γεωπόνο και δεν αντικαθιστούν τη συμβουλή ενός ειδικού: για φυτοπροστασία σε μεγάλη έκταση, σοβαρές ασθένειες ή επαγγελματική καλλιέργεια, ζήτα γνώμη από γεωπόνο της περιοχής σου.`;

export const AuthorBioPage: React.FC<AuthorBioPageProps> = ({ articles, onOpenArticle, onBack }) => {
  const byTeam = articles.filter((a) => a.author?.name === TEAM_NAME);

  useEffect(() => {
    document.title = pageTitle(`${TEAM_NAME} — Ποιοι είμαστε και πώς γράφονται οι οδηγοί | SmartGarden.gr`);
    const meta = document.querySelector('meta[name="description"]');
    if (meta) {
      meta.setAttribute('content', metaDescription(`Ποιοι είμαστε στο SmartGarden.gr, πώς γράφονται και ελέγχονται οι οδηγοί κηπουρικής και ποια άρθρα έχουμε δημοσιεύσει.`));
    }
  }, []);

  return (
    <div role="main" className="min-h-screen bg-slate-900 py-8 px-4 sm:px-6 lg:px-8">
      <div className="max-w-4xl mx-auto space-y-8">
        <button
          onClick={onBack}
          className="flex items-center gap-2 text-sm text-emerald-400 hover:text-emerald-300 font-semibold cursor-pointer"
        >
          <ArrowLeft className="w-4 h-4" />
          Πίσω στην αρχική
        </button>

        <div className="bg-slate-950/90 border border-slate-800 rounded-3xl p-6 sm:p-8 space-y-5">
          <div className="flex items-center gap-4">
            <img
              src="/icon-192.png"
              alt="SmartGarden.gr"
              width={64}
              height={64}
              className="w-16 h-16 rounded-2xl shrink-0"
            />
            <div>
              <h1 className="text-2xl font-extrabold text-slate-100 tracking-tight">{TEAM_NAME}</h1>
              <p className="text-emerald-400 font-semibold text-sm">{TEAM_ROLE}</p>
            </div>
          </div>

          <p className="text-sm text-slate-300 leading-relaxed">{TEAM_INTRO}</p>
          <p className="text-sm text-slate-300 leading-relaxed">{TEAM_HOW}</p>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-2">
            <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-3 flex items-center gap-2.5">
              <Sparkles className="w-4 h-4 text-emerald-400 shrink-0" />
              <span className="text-xs text-slate-300">Γράφονται με τεχνητή νοημοσύνη</span>
            </div>
            <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-3 flex items-center gap-2.5">
              <ShieldCheck className="w-4 h-4 text-emerald-400 shrink-0" />
              <span className="text-xs text-slate-300">Ελέγχονται πριν δημοσιευθούν</span>
            </div>
            <div className="bg-slate-900/80 border border-slate-800 rounded-xl p-3 flex items-center gap-2.5">
              <BookOpen className="w-4 h-4 text-emerald-400 shrink-0" />
              <span className="text-xs text-slate-300">{byTeam.length} δημοσιευμένοι οδηγοί</span>
            </div>
          </div>
        </div>

        <div className="space-y-4">
          <h2 className="text-lg font-bold text-slate-100">Τελευταίοι οδηγοί</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {byTeam.slice(0, 20).map((article) => (
              <button
                key={article.id}
                onClick={() => onOpenArticle(article)}
                className="text-left bg-slate-950/90 border border-slate-800 hover:border-emerald-500/40 rounded-2xl overflow-hidden transition-colors cursor-pointer group"
              >
                <div className="aspect-video overflow-hidden bg-slate-900">
                  <img
                    src={sizedImage(article.image, 360, 203)}
                    alt={article.title.el}
                    loading="lazy"
                    className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
                  />
                </div>
                <div className="p-4">
                  <h3 className="text-sm font-bold text-slate-100 leading-snug line-clamp-2">{article.title.el}</h3>
                </div>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
