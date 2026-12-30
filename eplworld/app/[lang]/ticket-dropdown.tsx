"use client";

import {useEffect,useId,useRef,useState,type KeyboardEvent} from "react";
import {Check,ChevronDown} from "lucide-react";

type Props={
  label:string;
  value:string;
  options:{value:string;label:string}[];
  onChange:(next:string)=>void;
};

export default function TicketDropdown({label,value,options,onChange}:Props){
  const id=useId();
  const wasOpen=useRef(false);
  const trigger=useRef<HTMLButtonElement>(null);
  const menu=useRef<HTMLUListElement>(null);
  const [open,setOpen]=useState(false);
  const [cursor,setCursor]=useState(0);
  const search=useRef({text:"",time:0});
  const selected=Math.max(0,options.findIndex(o=>o.value===value));
  const active=Math.min(cursor,options.length-1);

  useEffect(()=>{
    if(!open)return;
    const dismiss=(e:Event)=>{
      if(e.target!==menu.current)menu.current?.hidePopover();
    };
    window.addEventListener("resize",dismiss);
    window.addEventListener("scroll",dismiss,true);
    return ()=>{
      window.removeEventListener("resize",dismiss);
      window.removeEventListener("scroll",dismiss,true);
    };
  },[open]);

  function position(){
    const button=trigger.current!,list=menu.current!;
    const box=button.getBoundingClientRect();
    const width=Math.min(innerWidth-24,Math.max(240,box.width));
    const x=getComputedStyle(button).direction==="rtl"?box.right-width:box.left;
    const below=innerHeight-box.bottom-18,above=box.top-18;
    const flip=below<Math.min(260,options.length*44+12)&&above>below;
    Object.assign(list.style,{
      width:width+"px",left:Math.max(12,Math.min(x,innerWidth-width-12))+"px",
      top:flip?"auto":box.bottom+6+"px",bottom:flip?innerHeight-box.top+6+"px":"auto",
      maxHeight:Math.min(320,flip?above:below)+"px"
    });
  }
  function move(index:number){
    const next=Math.max(0,Math.min(index,options.length-1));
    setCursor(next);
    const list=menu.current!;
    const row=list.children[next] as HTMLElement;
    if(row.offsetTop<list.scrollTop)list.scrollTop=row.offsetTop;
    else if(row.offsetTop+row.offsetHeight>list.scrollTop+list.clientHeight)
      list.scrollTop=row.offsetTop+row.offsetHeight-list.clientHeight;
  }
  function show(){
    position();
    menu.current!.showPopover();
    move(selected);
  }
  function pick(index:number){
    menu.current!.hidePopover();
    trigger.current?.focus({preventScroll:true});
    onChange(options[index].value);
  }
  function keyDown(e:KeyboardEvent<HTMLButtonElement>){
    if(e.ctrlKey||e.metaKey||e.altKey)return;
    if(e.key==="Tab"||e.key==="Escape"){menu.current?.hidePopover();return}
    if(e.key==="Enter"||e.key===" "){
      e.preventDefault();
      if(open)pick(active);else show();
      return;
    }
    const keys=["ArrowDown","ArrowUp","Home","End"];
    if(!keys.includes(e.key)&&e.key.length!==1)return;
    e.preventDefault();
    if(!open)show();
    if(e.key==="Home")move(0);
    else if(e.key==="End")move(options.length-1);
    else if(e.key==="ArrowDown"||e.key==="ArrowUp"){
      if(open)move(active+(e.key==="ArrowDown"?1:-1));
    }else{
      const now=Date.now();
      const text=(now-search.current.time<650?search.current.text:"")+e.key.toLowerCase();
      search.current={text,time:now};
      const index=options.findIndex(o=>o.label.toLowerCase().startsWith(text));
      if(index>=0)move(index);
    }
  }
  return <div className="ticket-select">
    <button type="button" ref={trigger} role="combobox" aria-label={label}
      aria-controls={id} aria-expanded={open} aria-haspopup="listbox"
      aria-activedescendant={open?optionId(active):undefined} data-active={selected>0}
      onPointerDown={()=>{wasOpen.current=!!menu.current?.matches(":popover-open")}}
      onClick={e=>{
        if((e.detail && wasOpen.current)||menu.current?.matches(":popover-open"))menu.current?.hidePopover();
        else show();
        wasOpen.current=false;
      }} onKeyDown={keyDown}>
      <span>{options[selected].label}</span><ChevronDown/>
    </button>
    <ul id={id} ref={menu} role="listbox" aria-label={label} popover="auto"
      onToggle={e=>setOpen(e.currentTarget.matches(":popover-open"))}
      onMouseDown={e=>e.preventDefault()}>
      {options.map((option,i)=><li key={option.value} role="option" id={optionId(i)}
        aria-selected={i===selected} data-cursor={active===i}
        onPointerMove={e=>{if(e.pointerType==="mouse")setCursor(i)}} onClick={()=>pick(i)}>
        <bdi>{option.label}</bdi>{i===selected&&<Check/>}
      </li>)}
    </ul>
  </div>;
  function optionId(index:number){return id+"-"+index}
}
