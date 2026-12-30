import "../event.css";

export default function EventLoading(){
  return <div className="event-detail event-viewport" aria-busy="true">
    <div className="fixture-strip shimmer"/>
    <div className="ticket-market">
      <div className="shimmer map-loading"/>
      <div className="loading-offers">{[1,2,3,4].map(i=><div className="shimmer" key={i}/>)}</div>
    </div>
  </div>;
}
