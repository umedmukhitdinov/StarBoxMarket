"use client"
import {Avatar,Profile,Editor,type Person,type Post} from "./People"
import React,{useEffect,useRef,useState} from "react"
import {Box,Search,Heart,UserRound,MapPin,CalendarClock,Warehouse,ShieldCheck,X,ArrowRight,Plus,Minus,LogOut,Check} from "lucide-react"
import Orders,{type Order} from "./Orders"
import Art from "./Art"

import Shorts,{type Clip} from "./Shorts"
import Register from "./Register"
import Auctions,{type Lot,type Demand} from "./Auctions"
import {api,type Offer} from "./client"
import {Clapperboard,Gavel} from "lucide-react"
type Hold={id:string,name:string,title:string,status:string,quantity:number,unit_price:number,expires:number}
type Stock={name:string,title:string,location:string,warehouse:string,offer:string,on_hand:number,reserved:number}
type State={people?:Person[],reposts?:Post[],smsDemo?:boolean,private?:boolean,clips?:Clip[],requests?:Demand[],auctions?:Lot[],avatar?:string,clock?:number,orders?:Order[],reviews?:{product_id:string,store_name:string,product_rating:number,seller_rating:number,delivery_rating:number,comment:string}[],offers:Offer[],user?:string,stock?:Stock[],holds?:Hold[],
  events?:{id:string,action:string,actor:string,created_at:string,subject:string}[]}

const money=(n:number)=>new Intl.NumberFormat("ru-RU").format(n/100)+" сомони"
export default function Market(){
  const [data,setData]=useState<State>({offers:[]})
  const [page,setPage]=useState("Каталог")
  const [scope,setScope]=useState("Все")
  const [category,setCategory]=useState("Все товары")
  const [search,setSearch]=useState("")
  const [sort,setSort]=useState("По названию")
  const [favorites,setFavorites]=useState<string[]>([])
  const [selected,setSelected]=useState("")
  const [register,setRegister]=useState(false)
  const [login,setLogin]=useState(false)
  const [error,setError]=useState("")
  const [busy,setBusy]=useState(false)
  const dialog=useRef<HTMLDialogElement>(null)
  const requestKeys=useRef(new Map<string,string>())
  const version=useRef(0)
  async function refresh(){
    const id=++version.current
    const state=await api("state")
    if(id===version.current) setData(state)
  }
  useEffect(()=>{
    setFavorites(JSON.parse(localStorage.getItem("favorites")||"[]"))
    function load(){refresh().catch(()=>setError("Нет связи с сервером"))}
    load()
    const route=()=>{
      if(location.pathname.startsWith("/@"))setPage(location.pathname.slice(1).toLowerCase())
      else setPage(location.hash==="#shorts"?"Shorts":location.hash==="#auctions"?"Аукционы":location.hash==="#feed"?"Лента":"Каталог")
    }
    route()
    window.addEventListener("hashchange",route)
    const timer=setInterval(()=>{if(!document.hidden)load()},15000)
    return ()=>{clearInterval(timer);window.removeEventListener("hashchange",route)}
  },[])
  useEffect(()=>{
    if(page!=="Аукционы")return
    const id=setInterval(()=>{if(!document.hidden)refresh().catch(()=>setError("Нет связи"))},1000)
    return ()=>clearInterval(id)
  },[page])
  useEffect(()=>{
    if(login||selected) dialog.current?.showModal()
    else dialog.current?.close()
  },[login,selected])
  function close(){
    setSelected("")
    setLogin(false)
    setRegister(false)
    setError("")
  }
  function navigate(name:string){
    close()
    const paths:Record<string,string>={"Shorts":"/#shorts","Аукционы":"/#auctions","Лента":"/#feed"}
    history.replaceState(null,"",name.startsWith("@")?"/"+name:paths[name]||"/")
    setScope("Все")
    setPage(name)
    setSearch("")
    setCategory("Все товары")
    window.scrollTo(0,0)
  }
  async function perform(action:string,body:object){
    if(busy)return
    setBusy(true)
    setError("")
    try{
      const response=await api(action,body)
      if(action==="login"||action==="register"){
        sessionStorage.setItem("session",response.token)
        if(action==="register")navigate("@"+String((body as {username:string}).username).toLowerCase())
        setRegister(false)
        setLogin(false)
      }
      if(action==="logout"){
        sessionStorage.removeItem("session")
        setData({offers:[]})
        navigate("Каталог")
      }
      if(action==="reserve"||action==="accept"){
        requestKeys.current.clear()
        navigate("Корзина")
      }
      if(action==="repost")navigate("Лента")
      if(action==="checkout")navigate("Заказы")
      await refresh()
    }catch(e){setError((e as Error).message)}
    finally{setBusy(false)}
  }
  function reserve(o:Offer){
    if(!data.user){setLogin(true);return}
    const id=JSON.stringify([data.user,o.offer,o.warehouse,o.price])
    if(!requestKeys.current.has(id))requestKeys.current.set(id,crypto.randomUUID())
    perform("reserve",{offer:o.offer,warehouse:o.warehouse,quantity:1,price:o.price,key:requestKeys.current.get(id)})
  }
  function favorite(id:string){
    const next=favorites.includes(id)?favorites.filter(x=>x!==id):[...favorites,id]
    setFavorites(next)
    localStorage.setItem("favorites",JSON.stringify(next))
  }
  const grouped=new Map<string,Offer[]>()
  for(const item of data.offers){
    const list=grouped.get(item.product_id)||[]
    list.push(item)
    grouped.set(item.product_id,list)
  }
  const matches=Array.from(grouped.values()).map(list=>list.find(x=>x.available)||list[0])
    .filter(x=>page!=="Избранное"||favorites.includes(x.product_id))
    .filter(x=>category==="Все товары"||x.category_id===category)
    .filter(x=>grouped.get(x.product_id)?.some(o=>[o.title,o.details,o.name,o.category_id].join(" ").toLowerCase().includes(search.trim().toLowerCase())))
    .sort((a,b)=>sort==="По названию"?a.title.localeCompare(b.title,"ru"):(a.price-b.price)*(sort==="Сначала дешевле"?1:-1))
  const offers=grouped.get(selected)||[]
  const item=offers[0]
  const tabs=[["Каталог",Box],["Shorts",Clapperboard],["Аукционы",Gavel],["Избранное",Heart]] as const
  const people=data.people||[]
  const me=people.find(p=>p.username===data.user)
  const person=people.find(p=>"@"+p.username===page)
  const term=search.trim().toLowerCase().replace(/^@/,"")
  const found=people.filter(p=>(scope!=="Продавцы"||p.seller)&&(scope!=="Покупатели"||!p.seller)&&
    ([p.username,p.bio].some(x=>x.toLowerCase().includes(term))||data.offers.some(o=>o.owner===p.username&&o.name.toLowerCase().includes(term))))
  const showProducts=!search||scope==="Все"||scope==="Товары"
  const warning=error&&<p role="alert">{error}</p>
  return <>
    <header><div className="wrap bar">
      <button className="brand" onClick={()=>navigate("Каталог")}><span><Box size={32}/><i>✦</i></span>StarBox<b>Market</b></button>
      <label className="search"><Search size={20}/><input aria-label="Поиск" placeholder="Товары, продавцы и покупатели" value={search}
        onChange={e=>{history.replaceState(null,"","/");setScope("Все");setSearch(e.target.value);setPage("Каталог");setCategory("Все товары")}}/></label>
      <span className="city"><MapPin size={17}/> Душанбе</span>
      {!data.user&&<button className="signup" onClick={()=>{setRegister(true);setLogin(true)}}>Регистрация</button>}
      <button className="primary" onClick={()=>data.user?navigate("@"+data.user):setLogin(true)}>
        {data.user?<Avatar value={data.avatar}/>:<UserRound size={18}/>} {data.user||"Войти"}</button>
      {data.user&&<button aria-label="Выйти" title="Выйти" onClick={()=>perform("logout",{})}><LogOut size={18}/></button>}
    </div>
    <nav className="wrap">
      {tabs.map(([name,Icon])=><button key={name} aria-pressed={name===page} onClick={()=>navigate(name)}><Icon/>{name}</button>)}
      <button aria-pressed={page==="Лента"} onClick={()=>navigate("Лента")}>Лента</button>
      <button className="sell-btn" onClick={()=>data.user?navigate("Продать товар"):setLogin(true)}><Plus/>Продать</button>
      {data.user&&<button aria-pressed={page==="Корзина"} onClick={()=>navigate("Корзина")}><CalendarClock/>Корзина</button>}
      {data.user&&<button aria-pressed={page==="Заказы"} onClick={()=>navigate("Заказы")}><Box/>Заказы</button>}
      {!!data.stock?.length&&<button aria-pressed={page==="Склады"} onClick={()=>navigate("Склады")}><Warehouse/>Склады</button>}
      {data.events&&<button aria-pressed={page==="Аудит"} onClick={()=>navigate("Аудит")}><ShieldCheck/>Аудит</button>}
    </nav></header>
    <main className="wrap">
    {!selected&&!login&&warning}
    {page==="Каталог"&&!search&&grouped.has("audio")&&<section className="hero">
      <div><small>КОЛЛЕКЦИЯ ЗВУКА</small><h1>Air Wave</h1><p>До 40 часов музыки на одном заряде</p>
      <button onClick={()=>setSelected("audio")}>Выбрать магазин <ArrowRight size={18}/></button></div>
      <Art kind="audio"/><span>✦</span>
    </section>}
    {["Каталог","Избранное"].includes(page)?<>
      <div className="line"><h2>{search?"Результаты поиска":page}</h2>
      {showProducts&&<select aria-label="Сортировка" value={sort} onChange={e=>setSort(e.target.value)}>
        {["По названию","Сначала дешевле","Сначала дороже"].map(x=><option key={x}>{x}</option>)}</select>}</div>
      {search&&<div className="chips">{["Все","Товары","Продавцы","Покупатели"].map(t=>
        <button key={t} aria-pressed={scope===t} onClick={()=>setScope(t)}>{t}</button>)}</div>}
      {search&&scope!=="Товары"&&<>
        {found.length>0&&<h3>Люди</h3>}
        <div className="people">{found.map(p=><button key={p.username} onClick={()=>navigate("@"+p.username)}>
          <Avatar value={p.avatar}/><span>@{p.username}<small>{p.seller?"Продавец":"Покупатель"}</small></span></button>)}</div>
        {!showProducts&&!found.length&&<p>Профили не найдены</p>}
      </>}
      {showProducts&&<>
      {search&&<h3>Товары</h3>}
      <div className="chips">{["Все товары",...Array.from(new Set(data.offers.map(x=>x.category_id)))].map(k=>
        <button key={k} aria-pressed={category===k} onClick={()=>setCategory(k)}>{k}</button>)}</div>
      <div className="gridlist">{matches.map(o=><article key={o.product_id}>
        <button className="product" onClick={()=>setSelected(o.product_id)}>
          <Art kind={o.illustration}/><strong>{grouped.get(o.product_id)!.length>1?"от ":""}{money(o.price)}</strong>
          {o.title}<small>{o.details}</small>
          <span className="seller">{o.name} {grouped.get(o.product_id)!.length>1?" +1":""}</span>
          <span className="choose">{o.available?"Выбрать":"Нет в наличии"} <ArrowRight size={17}/></span>
        </button>
        <button className="heart" aria-label="В избранное" aria-pressed={favorites.includes(o.product_id)} onClick={()=>favorite(o.product_id)}><Heart size={20}/></button>
      </article>)}</div>
      {!matches.length&&<p>{page==="Избранное"?"Добавьте товары с помощью сердечка":"Подходящих товаров пока нет"}</p>}
      </>}
    </>:page.startsWith("@")?null:<h2>{page}</h2>}
    {page.startsWith("@")&&data.people&&!person&&<h2>Профиль не найден</h2>}
    {(person||page==="Лента")&&<Profile key={page} person={person&&me===person?{...person,avatar:data.avatar}:person}
      posts={(data.reposts||[]).filter(r=>!person||r.author===person.username)} offers={data.offers} clips={data.clips||[]}
      user={data.user} navigate={navigate} product={setSelected} repost={(kind,id)=>perform("repost",{kind,id})}/>}
    {me&&(page==="Настройки"||page==="Продать товар")&&<Editor key={page} me={me} avatar={data.avatar}
      hidden={!!data.private} sell={page==="Продать товар"} refresh={refresh} done={()=>navigate("@"+me.username)}/>}
    {page==="Shorts"&&data.clips&&<Shorts clips={data.clips} offers={data.offers} user={data.user} busy={busy}
      blocked={!!selected||login} login={()=>setLogin(true)} product={setSelected} buy={reserve}
      action={async (path,body)=>{if(!data.user){setLogin(true);return}await perform(path,body)}}/>}
    {page==="Аукционы"&&<Auctions requests={data.requests||[]} lots={data.auctions||[]} offers={data.offers} clock={data.clock||0} user={data.user}
      busy={busy} cart={()=>navigate("Корзина")} action={(path,body)=>data.user?perform(path,body):setLogin(true)}/>}
    {page==="Заказы"&&<Orders orders={data.orders||[]} busy={busy} perform={perform}/>}
    {page==="Корзина"&&(data.holds?.length?data.holds.map(h=><div className="row" key={h.id}>
      <div><b>{h.title}</b><p>{h.name} · {money(h.unit_price*h.quantity)}</p></div>
      {h.status==="held"?<>До {new Date(h.expires*1000).toLocaleTimeString("ru-RU")}
        <button className="primary" disabled={busy} onClick={()=>perform("checkout",{id:h.id})}>Самовывоз · Оплатить (демо)</button>
        <button disabled={busy} onClick={()=>perform("release",{id:h.id})}>Отменить бронь</button></>:h.status==="expired"?"Истекла":"Отменена"}
    </div>):<p>Здесь появятся ваши бронирования</p>)}
    {page==="Склады"&&data.stock?.map(s=><div className="row" key={s.offer+s.warehouse}>
      <div><b>{s.title}</b><p>{s.name} · {s.location}</p></div>
      <span>На складе {s.on_hand} · В резерве {s.reserved}</span>
      <div className="controls">{[-1,1].map(delta=><button key={delta} disabled={busy||(delta<0&&s.on_hand===s.reserved)}
        aria-label={delta>0?"Принять единицу":"Списать единицу"}
        onClick={()=>perform("adjust",{offer:s.offer,warehouse:s.warehouse,delta})}>{delta>0?<Plus/>:<Minus/>}</button>)}</div>
    </div>)}
    {page==="Аудит"&&data.events?.map(e=><div className="row" key={e.id}>
      <b>{e.actor||"Система"} · {e.action}</b><small>{e.subject}</small>{new Date(e.created_at).toLocaleString("ru-RU")}</div>)}
    </main>
    <footer className="wrap">StarBoxMarket · Торговля начинается с доверия · Локальная версия</footer>
    <dialog ref={dialog} onCancel={close}>
      <button className="close" aria-label="Закрыть" onClick={close}><X/></button>
      {login&&register?<Register demo={data.smsDemo!==false} perform={perform} busy={busy}/>:login?<form onSubmit={e=>{e.preventDefault();perform("login",Object.fromEntries(new FormData(e.currentTarget)))}}>
        <h2>Вход в StarBoxMarket</h2>
        <label>Имя пользователя<input name="username" required autoComplete="username"/></label>
        <label>Пароль<input type="password" name="password" required autoComplete="current-password"/></label>
        <button className="primary" disabled={busy}>Войти</button>
        <button type="button" onClick={()=>{setError("");setRegister(true)}}>Регистрация</button>
      </form>:item&&<>
        <Art kind={item.illustration}/><h2>{item.title}</h2><p>{item.details}</p>
        <p>В корзине товар бронируется на 15 минут</p>
        {offers.map(o=><div className="row" key={o.offer+o.warehouse}>
          <div><a href={"/@"+o.owner}>{o.name}</a><p>{money(o.price)} · {o.available} шт.</p></div>
          <button className="primary" disabled={busy||(!o.owned&&!o.available)} onClick={()=>o.owned?perform("repost",{kind:"offer",id:o.offer}):reserve(o)}>{o.owned?"Репост":o.available?"Забронировать":"Нет в наличии"}</button></div>)}
        {data.reviews?.filter(r=>r.product_id===selected).map((r,index)=><div className="row" key={index}>
          <b>{r.store_name} · Проверенная покупка</b>
          <small>Товар {r.product_rating}/5 · Продавец {r.seller_rating}/5 · Доставка {r.delivery_rating}/5</small>
          <p>{r.comment}</p>
        </div>)}
      </>}
      {warning}
    </dialog>
  </>
}
