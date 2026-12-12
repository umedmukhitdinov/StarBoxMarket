export type Offer={owner:string,owned:boolean,product_id:string,title:string,details:string,illustration:string,name:string,
  category_id:string,offer:string,warehouse:string,price:number,currency:string,available:number}
export async function api(path:string,body?:object){
  const res=await fetch("/api/"+path,{
    method:body?"POST":"GET",cache:"no-store",
    headers:{"Content-Type":"application/json","Authorization":"Bearer "+(sessionStorage.getItem("session")||"")},
    body:body?JSON.stringify(body):undefined
  })
  const value=await res.json()
  if(!res.ok) throw Error(value.error||"Ошибка сервера")
  return value
}
