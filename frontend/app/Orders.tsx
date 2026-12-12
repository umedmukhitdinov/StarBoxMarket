import React from "react"

const labels={paid:"Оплачен",sent:"Отправлен",received:"Получен",refunded:"Возврат"}
export type Order={
  id:string,title:string,store_name:string,status:keyof typeof labels,amount:number,
  commission:number,mine:boolean,reviewed:boolean,quantity:number
}
type Props={
  orders:Order[], busy:boolean, perform:(action:string,body:object)=>Promise<void>
}

export default function Orders({orders,busy,perform}:Props){
  if(!orders.length)return <p>Оформите заказ из корзины</p>
  return <>
    <p>Самовывоз в Душанбе · Все расчёты демонстрационные</p>
    {orders.map(o=><div key={o.id} className="row">
      <div><b>{o.title} × {o.quantity} · {o.amount/100} TJS</b>
        <p>{o.store_name} · {labels[o.status]} · № {o.id.slice(0,8)}</p>
        {!o.mine&&<p>Комиссия {o.commission/100} TJS · к выплате {(o.amount-o.commission)/100} TJS</p>}
      </div>
      {o.status==="paid"&&<button disabled={busy} onClick={()=>perform(o.mine?"refund":"ship",{id:o.id})}>
        {o.mine?"Отменить и вернуть оплату":"Передать на выдачу"}</button>}
      {o.mine&&o.status==="sent"&&<button disabled={busy} onClick={()=>perform("receive",{id:o.id})}>Подтвердить получение</button>}
      {o.mine&&o.status==="received"&&!o.reviewed&&<form onSubmit={event=>{
        event.preventDefault()
        const fields=new FormData(event.currentTarget)
        perform("review",{id:o.id,comment:fields.get("comment"),product_rating:Number(fields.get("product")),
          seller_rating:Number(fields.get("seller")),delivery_rating:Number(fields.get("delivery"))})
      }}>
        {Object.entries({product:"Товар",seller:"Продавец",delivery:"Доставка"}).map(([field,label])=>
          <label key={field}>{label} <select name={field} required defaultValue="">
            <option disabled value="">Ваша оценка</option>
            {[5,4,3,2,1].map(n=><option key={n}>{n}</option>)}
          </select></label>)}
        <input required name="comment" aria-label="Ваш отзыв" placeholder="Ваш отзыв" maxLength={1500}/>
        <button disabled={busy}>Опубликовать отзыв</button>
      </form>}
    </div>)}
  </>
}
