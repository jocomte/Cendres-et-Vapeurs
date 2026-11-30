/* Point d'entrée : styles globaux, Router, contextes, application */

// ⚠ Les styles globaux sont importés EN PREMIER : les CSS des pages, chargés
// ensuite par les composants, peuvent ainsi les surcharger (ordre de la cascade).
// Polices hébergées dans le projet (fonctionnent même sans Internet le jour de la soutenance)
import '@fontsource/special-elite/400.css';
import '@fontsource/ibm-plex-mono/400.css';
import '@fontsource/ibm-plex-mono/500.css';
import '@fontsource/ibm-plex-mono/600.css';
import './styles/global.css';

import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import AppProviders from './context/AppProviders';
import App from './App.jsx';

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter>
      <AppProviders>
        <App />
      </AppProviders>
    </BrowserRouter>
  </StrictMode>
);
