import "./checkout.css";

export default function Loading(){
  return <div className="checkout-page checkout-loading" aria-busy="true">
    <div className="checkout-heading"/>
    <div className="checkout-grid"><aside/><section/></div>
  </div>;
}
