import React, { useEffect, useState } from 'react';

/**
 * Asks once whether Google Analytics may run. Nothing is loaded or sent to Analytics before "Αποδοχή":
 * the loader itself lives in index.html (window.sgAnalytics), so a returning visitor who accepted is
 * counted without waiting for React.
 *
 * It exists because Google's own message (AdSense > Privacy & messaging) was published but never shown
 * ("Messages shown: 0", site not approved), so Analytics recorded zero visits from September to December
 * 2026. If that message ever starts appearing, remove this component: two banners would ask twice.
 *
 * The link /#cookies reopens it, so the choice can be withdrawn as easily as it was given.
 */
declare global {
  interface Window {
    sgAnalytics?: { choice: () => 'granted' | 'denied' | null; set: (v: 'granted' | 'denied') => void };
  }
}

export const ConsentBanner: React.FC = () => {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const onHash = () => { if (window.location.hash === '#cookies') setOpen(true); };
    onHash();
    window.addEventListener('hashchange', onHash);

    // After first paint has settled, and never on top of Google's own message.
    let timer: number | undefined;
    if (window.sgAnalytics && window.sgAnalytics.choice() === null) {
      timer = window.setTimeout(() => {
        if (!document.querySelector('.fc-consent-root')) setOpen(true);
      }, 1500);
    }
    return () => { window.removeEventListener('hashchange', onHash); window.clearTimeout(timer); };
  }, []);

  if (!open) return null;

  const choose = (v: 'granted' | 'denied') => {
    window.sgAnalytics?.set(v);
    if (window.location.hash === '#cookies') {
      window.history.replaceState(window.history.state, '', window.location.pathname + window.location.search);
    }
    setOpen(false);
  };

  return (
    <section className="sg-consent" aria-labelledby="sg-consent-title">
      <p id="sg-consent-title" className="sg-consent-title">Cookies στατιστικών</p>
      <p className="sg-consent-text">
        Με την άδειά σας, μετράμε με το Google Analytics ποιοι οδηγοί διαβάζονται. Το site λειτουργεί το ίδιο και χωρίς αυτά.{' '}
        <a href="/privacy">Πολιτική Απορρήτου</a>
      </p>
      <div className="sg-consent-actions">
        <button type="button" className="sg-btn sg-consent-btn" onClick={() => choose('denied')}>Απόρριψη</button>
        <button type="button" className="sg-btn sg-consent-btn" onClick={() => choose('granted')}>Αποδοχή</button>
      </div>
    </section>
  );
};
