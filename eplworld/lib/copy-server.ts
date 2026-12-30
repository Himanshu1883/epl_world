import "server-only";
import {cache,use} from "react";
import {publicRead} from "./django";
import {translator,type Dictionary} from "./interface-copy";

export const interfaceCopy=cache(async():Promise<Dictionary>=>{
  try{
    const response=await publicRead("/api/public/interface-copy/",15);
    if(response.ok)return await response.json();
  }catch{
    // The storefront must still work during CMS maintenance.
  }
  return {};
});
export async function getCopy(group:string){
  return translator(await interfaceCopy(),group);
}
export function useServerCopy(group:string){
  return translator(use(interfaceCopy()),group);
}
