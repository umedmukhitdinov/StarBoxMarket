import {Avatar} from "./People"
import React,{useEffect,useRef,useState} from "react"
import {Heart,Bookmark,MessageCircle,Volume2,VolumeX,ChevronUp,ChevronDown,ShoppingBag,Play,Plus} from "lucide-react"
import type {Offer} from "./client"

export type Clip={id:string,author:string,avatar?:string,caption:string,ad:boolean,offer_id:string,
  liked:boolean,saved:boolean,following:boolean,likes:number,comments:{author:string,content:string}[]}
type Props={clips:Clip[],offers:Offer[],user?:string,busy:boolean,blocked:boolean,
  action:(name:string,body:object)=>Promise<void>,login:()=>void,product:(id:string)=>void,buy:(offer:Offer)=>void}

function Player({id,active,save,muted}:{id:string,active:boolean,save:boolean,muted:boolean}){
  const video=useRef<HTMLVideoElement>(null)
  const [paused,setPaused]=useState(true)
  const [failed,setFailed]=useState(false)
  useEffect(()=>{
    const el=video.current!
    if(!active||save)el.pause()
    else el.play().catch(()=>setPaused(true))
  },[active,save])
  return <button className="screen" aria-label={paused?"Смотреть":"Пауза"} onClick={()=>{
    const el=video.current!
    if(el.paused)el.play().catch(()=>setFailed(true))
    else el.pause()
  }}>
    <video src={"/api/video/"+id} loop playsInline muted={muted} ref={video} preload="none"
      onPlaying={()=>setPaused(false)} onPause={()=>setPaused(true)} onError={()=>setFailed(true)}/>
    {failed?<span>Ошибка воспроизведения</span>:paused&&<Play fill="white" size={48}/>}
  </button>
}

export default function Shorts({clips,offers,user,busy,blocked,action,login,product,buy}:Props){
  const [mode,setMode]=useState("Для вас")
  const [active,setActive]=useState("")
  const [muted,setMuted]=useState(true)
  const [save,setSave]=useState(false)
  const [panel,setPanel]=useState("")
  const [message,setMessage]=useState("")
  const [loading,setLoading]=useState(false)
  const list=useRef<HTMLDivElement>(null)
  const [preferred]=useState(()=>new Set(clips.filter(x=>x.following||x.liked||x.saved).map(x=>x.author)))
  const feed=clips.filter(x=>mode==="Для вас"||(mode==="Подписки"?x.following:x.saved))
  if(mode==="Для вас")feed.sort((a,b)=>Number(preferred.has(b.author))-Number(preferred.has(a.author)))
  const ids=feed.map(x=>x.id).join(",")
  useEffect(()=>{setSave(localStorage.getItem("saveData")==="1")},[])
  useEffect(()=>{
    const root=list.current!
    const observer=new IntersectionObserver(entries=>{
      for(const entry of entries)if(entry.isIntersecting)setActive(entry.target.id)
    },{root,threshold:.6})
    Array.from(root.children).forEach(el=>observer.observe(el))
    return ()=>observer.disconnect()
  },[ids])
  const index=Math.max(0,feed.findIndex(x=>x.id===active))
  function step(n:number){list.current?.children[index+n]?.scrollIntoView({block:"nearest",behavior:"smooth"})}
  async function publish(form:HTMLFormElement){
    const data=new FormData(form)
    const file=data.get("video") as File
    if(file.size>8388608){setMessage("Размер файла превышает 8 МБ");return}
    const url=URL.createObjectURL(file)
    setLoading(true)
    setMessage("")
    try{
      const test=document.createElement("video")
      await new Promise<void>((ok,fail)=>{
        test.onloadedmetadata=()=>test.videoWidth&&test.duration<=90?ok():fail()
        test.onerror=fail
        test.src=url
      })
      const video=await new Promise<string>((ok,fail)=>{
        const reader=new FileReader()
        reader.onload=()=>ok(String(reader.result).split(",")[1])
        reader.onerror=fail
        reader.readAsDataURL(file)
      })
      await action("publish",{caption:data.get("caption"),offer:data.get("offer"),video,ad:data.has("ad")})
      setMode("Для вас")
      setPanel("")
      list.current?.scrollTo(0,0)
    }catch{setMessage("Проверьте видео. Нужен воспроизводимый MP4 или WebM до 90 секунд.")}
    finally{URL.revokeObjectURL(url);setLoading(false)}
  }
  return <section className="shorts">
    <div className="shortbar">
      {["Для вас","Подписки","Сохранённые"].map(m=><button key={m} aria-pressed={mode===m} onClick={()=>{
        if(!user&&m!=="Для вас"){login();return}
        setMode(m);setPanel("");list.current?.scrollTo(0,0)
      }}>{m}</button>)}
      <button className="primary" onClick={()=>user?setPanel(panel==="upload"?"":"upload"):login()}><Plus size={18}/>Видео</button>
    </div>
    <div className="stage">
    <div ref={list} className="reels" tabIndex={0} aria-label="Вертикальная лента Shorts">
      {feed.map((clip,i)=>{
        const offer=offers.find(o=>o.offer===clip.offer_id)
        function mark(name:string,value:boolean){action("clip",{id:clip.id,action:name,enabled:!value})}
        return <section className="reel" id={clip.id} key={clip.id}>
          {Math.abs(index-i)<=1&&<Player id={clip.id} active={i===index&&!panel&&!blocked} save={save} muted={muted}/>}
          <div className="caption">
            {clip.ad&&<small>Реклама</small>}
            <div className="controls"><a className="controls" href={"/@"+clip.author}><Avatar value={clip.avatar}/>@{clip.author}</a>
            {user===clip.author&&<button disabled={busy} onClick={()=>action("repost",{kind:"clip",id:clip.id})}>Репост</button>}
            {user!==clip.author&&<button disabled={busy} onClick={()=>mark("follow",clip.following)}>{clip.following?"Вы подписаны":"Подписаться"}</button>}</div>
            <p>{clip.caption}</p>
            {offer&&<div className="buy">
              <button onClick={()=>product(offer.product_id)}>{offer.title} · {offer.price/100} TJS</button>
              <button aria-label="В корзину" className="primary" disabled={!offer.available||busy} onClick={()=>buy(offer)}>{offer.available?<ShoppingBag size={21}/>:"Нет"}</button>
            </div>}
          </div>
          <div className="rail">
            <button aria-label="Звук" onClick={()=>setMuted(!muted)}>{muted?<VolumeX/>:<Volume2/>}</button>
            <button aria-label="Нравится" aria-pressed={!!clip.liked} disabled={busy} onClick={()=>mark("like",clip.liked)}><Heart/>{clip.likes}</button>
            <button aria-label="Комментарии" onClick={()=>setPanel(clip.id)}><MessageCircle/>{clip.comments.length}</button>
            <button aria-label="Сохранить видео" aria-pressed={!!clip.saved} disabled={busy} onClick={()=>mark("save",clip.saved)}><Bookmark/></button>
          </div>
        </section>
      })}
    </div>
    {!feed.length&&<p className="empty">В этой подборке пока нет видео</p>}
    <div className="steps"><button aria-label="Предыдущий ролик" disabled={!index} onClick={()=>step(-1)}><ChevronUp/></button>
      <button aria-label="Следующий ролик" disabled={index>=feed.length-1} onClick={()=>step(1)}><ChevronDown/></button></div>
    {panel&&<aside>
      <button onClick={()=>setPanel("")}>Закрыть</button>
      {panel==="upload"?<form onSubmit={e=>{e.preventDefault();publish(e.currentTarget)}}>
        <h3>Новый ролик</h3>
        <label>MP4 или WebM · до 8 МБ и 90 секунд<input required name="video" type="file" accept="video/mp4,video/webm"/></label>
        <label>Описание<input required maxLength={300} name="caption"/></label>
        <label>Товар<select name="offer" required>{offers.map(o=><option key={o.offer} value={o.offer}>{o.title} · {o.name}</option>)}</select></label>
        <label><input name="ad" type="checkbox"/> Реклама</label>
        <p>{message}</p>
        <button className="primary" disabled={busy||loading}>Опубликовать</button>
      </form>:<>
        <h3>Комментарии</h3>
        {clips.find(c=>c.id===panel)?.comments.map((c,i)=><p key={i}><b>@{c.author}</b> {c.content}</p>)}
        {user?<form onSubmit={e=>{
          e.preventDefault()
          const form=e.currentTarget
          action("clip",{id:panel,action:"comment",text:new FormData(form).get("text")}).then(()=>form.reset())
        }}><input name="text" required maxLength={500} placeholder="Ваш комментарий"/><button className="primary" disabled={busy}>Отправить</button></form>
        :<button onClick={login}>Войти для ответа</button>}
      </>}
    </aside>}
    </div>
    <label><input type="checkbox" checked={save} onChange={()=>{localStorage.setItem("saveData",save?"0":"1");setSave(!save)}}/> Экономия трафика · запуск по нажатию</label>
  </section>
}
