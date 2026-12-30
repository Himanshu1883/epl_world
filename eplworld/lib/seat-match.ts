export type Block={id:number;category:number;block_color:string;full_block_name:string};
type Offer={blockId:string;block:string;section:string;categoryId:string;category:string};
type Shape={section:string;stand?:string};

// Keep punctuation significant: A-1 and A1 can designate different sections.
export const normalize=(value:string)=>value.trim().toLowerCase();
const words=(s:string)=>normalize(s).replace(/[^\p{L}\p{N}]+/gu," ").trim();

export function matchSeat(x:Offer,plan:{blocks:Block[];shapes:Shape[]}|null){
  const none={key:"",name:x.section||x.block};
  if(!plan)return none;
  const code=normalize(x.block).replace(/^(?:block|tier)\s+/, "");
  const exact=normalize(x.section);
  const byId=x.blockId?plan.blocks.filter(b=>String(b.id)===x.blockId):[];
  const candidates=byId.length?byId:plan.blocks.filter(b=>{
    const name=normalize(b.full_block_name);
    if(exact)return name===exact;
    return code && (name===code || name.split("_").at(-1)===code);
  });
  const keys=new Set(candidates.filter(b=>!x.categoryId || String(b.category)===x.categoryId)
    .map(b=>normalize(b.full_block_name)));
  if(candidates.length && keys.size!==1)return none;
  const key=[...keys][0] || exact || code;
  if(key || x.blockId){
    if(!key || (exact && key!==exact) || (code && !byId.length && !exact && key!==code && !key.endsWith("_"+code)))return none;
    const match=plan.shapes.find(s=>!s.stand && normalize(s.section)===key);
    return match?{key,name:match.section}:none;
  }
  // A named stand identifies an area, never a particular seat.
  const title=" "+words(x.category)+" ";
  const stands=plan.shapes.filter(s=>s.stand && words(s.stand).length>=5 && title.includes(" "+words(s.stand)+" "));
  if(stands.length!==1)return none;
  return {key:normalize(stands[0].section),name:stands[0].stand!.replace(/-/g," ")};
}
