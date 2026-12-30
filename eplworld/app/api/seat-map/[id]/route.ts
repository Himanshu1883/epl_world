import { publicRead } from "@/lib/django";

export async function GET(_:Request,{params}:{params:Promise<{id:string}>}) {
  const {id}=await params;
  if(!/^[\w-]{1,64}$/.test(id)) return new Response(null,{status:404});
  try {
    const response=await publicRead(`/api/events/${id}/seat-map/`,300);
    if(!response.ok) return new Response(null,{status:response.status});
    const {data}=await response.json();
    const image=/^https:\/\//i.test(data.venue_image)?data.venue_image:"";
    let svg="";
    // Read geometry only from the known supplier bucket. Other maps remain images.
    if(image && new URL(image).origin==="https://listmyticket.s3.eu-west-2.amazonaws.com" && /\.svg($|\?)/i.test(image)){
      try {
        const file=await fetch(image,{redirect:"error",signal:AbortSignal.timeout(5000),next:{revalidate:3600}});
        if(file.ok && Number(file.headers.get("content-length"))<3000000) svg=await file.text();
      } catch { /* the original map is still available */ }
    }
    return Response.json({image,svg,blocks:data.blocks},{headers:{"Cache-Control":"private, max-age=300"}});
  } catch { return new Response(null,{status:503}); }
}
