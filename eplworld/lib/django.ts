import "server-only";

export async function django(path: string, init?: RequestInit) {
  const base = process.env.DJANGO_API_URL || "http://127.0.0.1:8018";
  const headers = new Headers(init?.headers);
  if (process.env.DJANGO_API_KEY) headers.set("x-api-key", process.env.DJANGO_API_KEY);
  return fetch(new URL(path, base), {
    ...init, headers, cache: "no-store", signal: init?.signal ?? AbortSignal.timeout(6000),
  });
}

// Public catalogue reads only. Keep hot responses bounded per server worker and
// collapse concurrent misses. Sessions, inventory and writes always use django().
type PublicCache={
  hot:Map<string,{expires:number;body:string}>;
  pending:Map<string,Promise<{status:number;body:string}>>;
};
const worker=globalThis as typeof globalThis & {eplPublicReads?:PublicCache};
const {hot,pending}=worker.eplPublicReads??={hot:new Map(),pending:new Map()};
export async function publicRead(path:string,seconds:number){
  if(!/^\/api\/(?:public\/(?:resolve|epl-pages|destinations|blog|interface-copy)|events|performers|tournaments)\//.test(path)
    ||path.includes("/inventory/"))throw Error("Not a public catalogue path");
  const hit=hot.get(path);
  if(hit && hit.expires>Date.now())return new Response(hit.body);
  hot.delete(path);
  let task=pending.get(path);
  if(!task){
    task=django(path).then(async response=>{
      const body=await response.text();
      if(response.status===200 && body.length<=256000 && !response.headers.has("set-cookie")){
        if(hot.size>=96)hot.delete(hot.keys().next().value!);
        hot.set(path,{body,expires:Date.now()+seconds*1000});
      }
      return {status:response.status,body};
    }).finally(()=>pending.delete(path));
    pending.set(path,task);
  }
  const {status,body}=await task;
  return new Response(body||null,{status});
}
