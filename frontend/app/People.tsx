import React,{useState} from "react"
import {Copy,Repeat2,UserRound} from "lucide-react"
import Art from "./Art"
import {api,type Offer} from "./client"
import type {Clip} from "./Shorts"

export type Person={username:string,bio:string,avatar?:string,seller:boolean}
export type Post={id:string,author:string,clip?:string,offer?:string,created:number}
export function Avatar({value}:{value?:string}){
  return <span className="avatar">{value?.startsWith("data:image/")?<img src={value} alt=""/>:value||<UserRound size={20}/>}</span>
}

function Upload({size,change}:{size:number,change:(image:string)=>void}){
  const [error,setError]=useState("")
  return <><input type="file" accept="image/jpeg,image/png,image/webp" onChange={async e=>{
    const file=e.target.files?.[0]
    if(!file)return
    setError("")
    try{
      if(file.size>12582912)throw Error()
      const photo=await createImageBitmap(file)
      const canvas=document.createElement("canvas")
      canvas.width=canvas.height=size
      const side=Math.min(photo.width,photo.height)
      canvas.getContext("2d")!.drawImage(photo,(photo.width-side)/2,(photo.height-side)/2,side,side,0,0,size,size)
      photo.close()
      change(canvas.toDataURL("image/jpeg",.9))
    }catch{setError("Выберите фото до 12 МБ в формате JPEG, PNG или WebP")}
  }}/>{error&&<small role="alert">{error}</small>}</>
}

type EditProps={me:Person,avatar?:string,hidden:boolean,sell:boolean,refresh:()=>Promise<void>,done:()=>void}
export function Editor({me,avatar,hidden,sell,refresh,done}:EditProps){
  const [image,setImage]=useState(sell?"":avatar||"⭐")
  const [error,setError]=useState("")
  const [busy,setBusy]=useState(false)
  async function submit(e:React.FormEvent<HTMLFormElement>){
    e.preventDefault()
    const values=new FormData(e.currentTarget)
    setBusy(true)
    setError("")
    try{
      if(sell)await api("sell",{...Object.fromEntries(values),image,price:Math.round(Number(values.get("price"))*100),quantity:Number(values.get("quantity"))})
      else await api("profile",{avatar:image,bio:values.get("bio"),private:values.has("private")})
      await refresh()
      done()
    }catch(err){setError((err as Error).message)}
    finally{setBusy(false)}
  }
  return <form className="editor" onSubmit={submit}>
    {sell?<>
      <label>Фото товара<Upload size={480} change={setImage}/></label>
      {image&&<img width={146} src={image} alt="Фото товара"/>}
      <label>Название<input name="title" required maxLength={90}/></label>
      <label>Описание<textarea name="details" required maxLength={500}/></label>
      <label>Категория <select name="category">{["Другое","Дом","Техника","Аксессуары"].map(c=><option key={c}>{c}</option>)}</select></label>
      <div className="line"><label>Цена в сомони<input type="number" step=".01" min=".01" name="price" required/></label>
      <label>В наличии<input type="number" name="quantity" min="1" max="100000" defaultValue="1" required/></label></div>
    </>:<>
      <div className="controls"><Avatar value={image}/><b>@{me.username}</b></div>
      <label>Изменить фото<Upload size={112} change={setImage}/></label>
      <div className="chips">{["⭐","🪐","🌙","🌿","🦊","🐼"].map(a=><button type="button" key={a} aria-pressed={a===image} onClick={()=>setImage(a)}>{a}</button>)}</div>
      <label>О себе<textarea name="bio" defaultValue={me.bio} maxLength={200} placeholder="Расскажите о себе или своих товарах"/></label>
      <label><input name="private" type="checkbox" defaultChecked={!!hidden}/> Скрыть аватар от других пользователей</label>
    </>}
    {error&&<p role="alert">{error}</p>}
    <button className="primary" disabled={busy||!image}>{sell?"Опубликовать товар":"Сохранить изменения"}</button>
  </form>
}

type Props={person?:Person,posts:Post[],offers:Offer[],clips:Clip[],user?:string,product:(id:string)=>void,
  navigate:(name:string)=>void,repost:(kind:string,id:string)=>void}
export function Profile({person,posts,offers,clips,user,product,navigate,repost}:Props){
  const [copied,setCopied]=useState("")
  const [tab,setTab]=useState("Товары")
  const mine=person?.username===user
  const items=Array.from(new Map(offers.filter(o=>o.owner===person?.username).map(o=>[o.offer,o])).values())
  const videos=clips.filter(x=>x.author===person?.username)
  return <>
    {person&&<>
      <section className="person">
        <Avatar value={person.avatar}/>
        <div><h2>@{person.username}</h2><p>{person.bio}</p>
          <button onClick={async()=>{
            const link=location.origin+"/@"+person.username
            try{await navigator.clipboard.writeText(link);setCopied("Ссылка скопирована")}
            catch{setCopied(link)}
          }}><Copy size={16}/>{copied||location.host+"/@"+person.username}</button>
        </div>
        {mine&&<button className="primary" onClick={()=>navigate("Настройки")}>Настройки</button>}
      </section>
      <div className="chips">{["Товары","Shorts","Репосты"].map(t=><button key={t} aria-pressed={tab===t} onClick={()=>setTab(t)}>{t}</button>)}</div>
      {tab==="Товары"&&!items.length&&<p>Пока нет опубликованных товаров</p>}
      {tab==="Shorts"&&!videos.length&&<p>Пока нет роликов</p>}
    </>}
    {(!person||tab==="Репосты")&&!posts.length&&<p>Здесь появятся репосты товаров и Shorts.</p>}
    <div className="gridlist shares">
    {person&&tab==="Товары"&&items.map(o=><article key={o.offer}>
      <button onClick={()=>product(o.product_id)}><Art kind={o.illustration}/>{o.title} · {o.price/100} TJS</button>
      {mine&&<button onClick={()=>repost("offer",o.offer)}><Repeat2/>Репост</button>}
    </article>)}
    {person&&tab==="Shorts"&&videos.map(v=><article key={v.id}>
      <video controls playsInline preload="metadata" src={"/api/video/"+v.id}/>
      <p>{v.ad?"Реклама · ":""}{v.caption}</p>
      {mine&&<button onClick={()=>repost("clip",v.id)}><Repeat2/>Репост</button>}
    </article>)}
    {(!person||tab==="Репосты")&&posts.map(post=>{
      const v=clips.find(x=>x.id===post.clip)
      const o=offers.find(x=>x.offer===(v?.offer_id||post.offer))
      return <article key={post.id}>
        <a href={"/@"+post.author}>@{post.author}</a>
        <small>{new Date(post.created).toLocaleString("ru-RU")}</small>
        {v&&<><video controls playsInline preload="metadata" src={"/api/video/"+v.id}/><p>{v.ad?"Реклама · ":""}{v.caption}</p></>}
        {o&&<button onClick={()=>product(o.product_id)}>{!v&&<Art kind={o.illustration}/>}{o.title} · {o.price/100} TJS</button>}
      </article>
    })}
    </div>
  </>
}
