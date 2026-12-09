/* Tunnel d'achat : panier → paiement → facture */
import { useEffect } from 'react';
import { Link } from 'react-router-dom';
import CheckoutSteps from '../components/cart/CheckoutSteps';
import CartTable from '../components/cart/CartTable';
import CartSummary from '../components/cart/CartSummary';
import PaymentForm from '../components/cart/PaymentForm';
import Invoice from '../components/cart/Invoice';
import { useShop } from '../context/ShopContext';
import '../styles/pages/panier.css';

export default function Panier() {
  const { cartCount, payStep, setPayStep, invoice } = useShop();

  // En revenant sur la page après une facture, on repart d'un panier neuf (comme la maquette)
  useEffect(() => {
    if (payStep === 'invoice') setPayStep('cart');
    // Volontairement exécuté une seule fois, à l'arrivée sur la page
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (payStep === 'invoice' && invoice) {
    return (
      <section aria-label="Facture">
        <CheckoutSteps step="invoice" />
        <Invoice invoice={invoice} />
      </section>
    );
  }

  if (payStep === 'pay') {
    return (
      <section aria-labelledby="t-pay">
        <CheckoutSteps step="pay" />
        <PaymentForm onBack={() => setPayStep('cart')} />
      </section>
    );
  }

  return (
    <section aria-labelledby="t-cart">
      <CheckoutSteps step="cart" />
      <h1 id="t-cart" className="cart-title">Panier de troc</h1>
      {cartCount === 0 ? (
        <div className="plate col empty">
          <p className="muted m0">Votre caisse est vide. Même les rats ont plus de provisions.</p>
          <Link className="btn link-btn" to="/vitrine">Retour à la vitrine</Link>
        </div>
      ) : (
        <div className="row">
          <CartTable />
          <CartSummary onValidate={() => setPayStep('pay')} />
        </div>
      )}
    </section>
  );
}
