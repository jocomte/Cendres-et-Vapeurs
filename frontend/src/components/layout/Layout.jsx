/* Structure commune à toutes les pages */
import Header from './Header';
import { AlertBanner, Footer, Loader, Toast } from './Feedback';
import Atmosphere from './Atmosphere';
import '../../styles/layout.css';

export default function Layout({ children }) {
  return (
    <>
      <Atmosphere />
      <AlertBanner />
      <Header />
      <main id="app" className="wrap" tabIndex={-1}>
        {children}
      </main>
      <Footer />
      <Toast />
      <Loader />
    </>
  );
}
