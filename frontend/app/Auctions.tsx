import React,{useState} from "react"
import Art from "./Art"
import type {Offer} from "./client"

export type Lot={id:string,offer_id:string,warehouse_id:string,title:string,name:string,
  starting_price:number,ends:number,closed:boolean,highest:number|null,mine:number|null,total:number,awarded:boolean}
export type Demand={id:string,product:string,budget:number,ends:number,mine:boolean,title:string,
  amount:number|null,leading:boolean,name:string}
type Props={requests:Demand[],lots:Lot[],offers:Offer[],clock:number,user?:string,busy:boolean,
  action:(path:string,body:object)=>void,cart:()=>void}
export default function Auctions({requests,lots,offers,clock,user,busy,action,cart}:Props){
  const [reverse,setReverse]=useState(false)
  const products=Array.from(new Map(offers.map(o=>[o.product_id,o])).values())
  const tabs=<div className="chips">
    <button aria-pressed={!reverse} onClick={()=>setReverse(false)}>Прямой</button>
    <button aria-pressed={reverse} onClick={()=>setReverse(true)}>Обратный</button>
  </div>
  if(reverse)return <>{tabs}
    <p>Покупатель задаёт бюджет на 15 минут. Продавцы снижают цену. Товар резервируется при принятии предложения.</p>
    <form className="row" onSubmit={e=>{
      e.preventDefault()
      const fields=new FormData(e.currentTarget)
      action("request",{product:fields.get("product"),amount:Math.round(Number(fields.get("budget"))*100)})
    }}>
      <select aria-label="Товар" name="product">{products.map(o=><option key={o.product_id} value={o.product_id}>{o.title}</option>)}</select>
      <label>Бюджет, TJS<input required type="number" step="0.01" min="0.01" name="budget"/></label>
      <button className="primary" disabled={busy}>{user?"Создать запрос":"Войти для запроса"}</button>
    </form>
    {requests.map(r=>{
      const choices=offers.filter(o=>o.owned&&o.product_id===r.product&&o.available)
      const max=r.amount?r.amount-1:r.budget
      return <div key={r.id} className="row">
        <div><b>{r.title} · до {r.budget/100} TJS</b><p>Осталось {Math.max(0,r.ends-clock)} с</p>
        {r.amount&&<p>{r.name} · {r.amount/100} TJS {r.leading?"· Вы лидируете":""}</p>}</div>
        {r.mine&&r.amount&&<button className="primary" disabled={busy} onClick={()=>action("accept",{id:r.id,amount:r.amount})}>Принять и забронировать</button>}
        {!r.mine&&!r.leading&&choices.length>0&&max>0&&<form onSubmit={e=>{
          e.preventDefault()
          const fields=new FormData(e.currentTarget)
          const choice=choices[Number(fields.get("store"))]
          action("quote",{id:r.id,offer:choice.offer,warehouse:choice.warehouse,amount:Math.round(Number(fields.get("price"))*100)})
        }}>
          <select aria-label="Магазин" name="store">{choices.map((o,i)=><option key={i} value={i}>{o.name}</option>)}</select>
          <label>Цена, TJS<input type="number" required min="0.01" step="0.01" max={max/100} name="price"/></label>
          <button disabled={busy} className="primary">Предложить цену</button>
        </form>}
      </div>
    })}
  </>
  const owned=offers.filter(o=>o.owned&&o.available&&!lots.some(l=>!l.closed&&l.offer_id===o.offer&&l.warehouse_id===o.warehouse))
  return <>{tabs}
    <p>Один товар · 3 минуты · шаг от 1 сомони. Победитель получает бронь в корзине на 15 минут.</p>
    {owned.length>0&&<form className="row" onSubmit={e=>{
      e.preventDefault()
      const key=new FormData(e.currentTarget).get("lot")
      const item=owned.find(o=>JSON.stringify([o.offer,o.warehouse])===key)
      if(item)action("auction",{offer:item.offer,warehouse:item.warehouse})
    }}>
      <select aria-label="Выберите лот" name="lot">{owned.map(o=><option key={o.offer} value={JSON.stringify([o.offer,o.warehouse])}>{o.title} · {o.price/100} TJS · {o.name}</option>)}</select>
      <button className="primary" disabled={busy}>Начать торги</button>
    </form>}
    {!lots.some(l=>!l.closed)&&<div className="row">Активных торгов пока нет. Аукцион запускает владелец магазина.</div>}
    <section className="lots">{lots.map(l=>{
      const o=offers.find(x=>x.offer===l.offer_id)
      const min=l.highest?l.highest+100:l.starting_price
      const seconds=Math.max(0,l.ends-clock)
      const lead=l.mine!=null&&l.highest===l.mine
      return <article key={l.id}>
        {o&&<Art kind={o.illustration}/>}
        <h3>{l.title}</h3>{l.name} · Ставок {l.total}
        <p>{l.highest?"Лучшая ставка":"Стартовая цена"} · <b>{(l.highest||l.starting_price)/100} TJS</b></p>
        {l.closed?<><p>{lead?"Вы выиграли":l.highest?"Торги завершены":"Завершён без ставок"}</p>
          {lead&&l.awarded&&<button onClick={cart}>Проверить бронь</button>}</>:<>
          <b className="timer">{Math.floor(seconds/60)}:{String(seconds%60).padStart(2,"0")}</b>
          {lead?<p>Ваша ставка лидирует</p>:o?.owned?<p>Ваш лот</p>:<form onSubmit={e=>{
            e.preventDefault()
            action("bid",{id:l.id,amount:Math.round(Number(new FormData(e.currentTarget).get("amount"))*100)})
          }}>
            <label>Сумма в сомони<input key={min} name="amount" type="number" step="0.01" min={min/100} defaultValue={min/100} required/></label>
            <button disabled={busy||!seconds} className="primary">{user?"Сделать ставку":"Войти для участия"}</button>
          </form>}
        </>}
      </article>
    })}</section>
  </>
}
