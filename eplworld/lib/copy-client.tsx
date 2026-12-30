"use client";
import {createContext,useContext,useMemo} from "react";
import {translator,type Dictionary} from "./interface-copy";

export const CopyProvider=createContext<Dictionary>({});
export function useCopy(group:string){
  const values=useContext(CopyProvider);
  return useMemo(()=>translator(values,group),[values,group]);
}
