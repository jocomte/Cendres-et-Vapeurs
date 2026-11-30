/* Étapes du tunnel d'achat : Panier → Paiement → Facture */
const STEPS = ['Panier', 'Paiement', 'Facture'];
const INDEX = { cart: 0, pay: 1, invoice: 2 };

export default function CheckoutSteps({ step }) {
  const current = INDEX[step];
  return (
    <ol className="steps noprint" aria-label="Étapes du tunnel d'achat">
      {STEPS.map((label, i) => (
        <li key={label} className={i === current ? 'cur' : i < current ? 'done' : ''} aria-current={i === current ? 'step' : undefined}>
          {i + 1}. {label}
        </li>
      ))}
    </ol>
  );
}
