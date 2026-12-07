/* Shared top-bar sheen trigger and EN/FR bilingual persistence for case study pages. */
'use strict';
(function () {
  const DICT = {
    en: {
      back_explorer: '← Back to National Explorer',
      hazard_canada: 'Canada',
      hazard_wildfire: 'Wildfire',
      hazard_flood: 'Flood',
      hazard_earthquake: 'Earthquake',
      hazard_tornado: 'Tornado',
      explore_cs: 'Explore the case studies',
      compare_layers: 'Compare satellite layers',
      open_full_map: 'Open full map ↗',
      interp_repro: 'Interpretation and reproducibility',
      hist_obs: 'Historical observations'
    },
    fr: {
      back_explorer: '← Retour à l’Explorateur national',
      hazard_canada: 'Canada',
      hazard_wildfire: 'Feu de forêt',
      hazard_flood: 'Inondation',
      hazard_earthquake: 'Séisme',
      hazard_tornado: 'Tornade',
      explore_cs: 'Explorer les études de cas',
      compare_layers: 'Comparer les couches satellites',
      open_full_map: 'Ouvrir la carte complète ↗',
      interp_repro: 'Interprétation et reproductibilité',
      hist_obs: 'Observations historiques'
    }
  };

  let lang = 'en';
  try {
    if (localStorage.getItem('canada_explorer_lang') === 'fr') lang = 'fr';
  } catch {}

  function applyLang(next) {
    lang = next === 'fr' ? 'fr' : 'en';
    document.documentElement.lang = lang;
    try { localStorage.setItem('canada_explorer_lang', lang); } catch {}
    document.querySelectorAll('[data-cs-i18n]').forEach(el => {
      const key = el.dataset.csI18n;
      if (DICT[lang][key]) el.textContent = DICT[lang][key];
    });
    document.querySelectorAll('[data-lang-opt]').forEach(el => {
      el.classList.toggle('active', el.dataset.langOpt === lang);
    });
  }

  document.addEventListener('DOMContentLoaded', () => {
    const btns = document.querySelectorAll('.hazard-btn');
    btns.forEach(b => b.classList.add('sheen-intro'));
    setTimeout(() => btns.forEach(b => b.classList.remove('sheen-intro')), 2600);

    applyLang(lang);
    const toggle = document.getElementById('lang-toggle');
    if (toggle) toggle.addEventListener('click', () => applyLang(lang === 'en' ? 'fr' : 'en'));
  });
})();
