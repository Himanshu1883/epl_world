"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { django } from "@/lib/django";
import type { Locale } from "@/lib/locale";

export async function startCheckout(lang:Locale,event_id:string,ticket_id:string,quantity:number) {
  if(!["ar","en"].includes(lang)||!Number.isInteger(quantity)||quantity<1||quantity>50)return false;
  try {
    const response=await django("/api/cart/",{
      method:"POST",signal:AbortSignal.timeout(25000),headers:{"Content-Type":"application/json"},
      body:JSON.stringify({event_id,ticket_id,quantity,locale:lang,storefront_inventory:true})
    });
    if(!response.ok)return false;
    const {data}=await response.json();
    if(!data?.cart_id||!data.cart_token)return false;
    (await cookies()).set("epl-cart",data.cart_id+"."+data.cart_token,{
      httpOnly:true,sameSite:"lax",secure:process.env.NODE_ENV==="production",path:"/",maxAge:3600
    });
  } catch {return false}
  redirect("/"+lang+"/checkout");
}
