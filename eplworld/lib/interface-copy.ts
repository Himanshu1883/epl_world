export type Dictionary=Record<string,Record<string,string>>;
export function translator(dictionary:Dictionary,group:string){
  const values=dictionary[group];
  return (source:string,existing?:string)=>{
    if(values && Object.hasOwn(values,source))return values[source];
    const shared=dictionary["fixture-labels"];
    if(shared && Object.hasOwn(shared,source))return shared[source];
    return existing || source;
  };
}

// Match supplier vocabulary before translation so filter values and checkout IDs stay unchanged.
const ticketTerms:Record<string,string>={
  "E-Ticket":"تذكرة إلكترونية","Mobile Ticket":"تذكرة جوّال","External Transfer":"تحويل عبر منصة خارجية",
  "Paper Ticket":"تذكرة ورقية","Mobile Transfer":"تحويل إلى الجوّال",
  "All Tickets Seated Together":"جميع المقاعد متجاورة","Not Seated Together":"مقاعد متفرقة",
};
export function ticketTerm(value:string,lang:string,ui:ReturnType<typeof translator>){
  const key=Object.keys(ticketTerms).find(term=>term.toLowerCase()===(value||"").trim().toLowerCase());
  return key?ui(lang==="ar"?ticketTerms[key]:key):value||"";
}
