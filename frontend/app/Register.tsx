import React,{useState} from "react"
import {api} from "./client"

export default function Register({perform,busy}:{perform:(path:string,body:object)=>Promise<void>,busy:boolean}){
  const [proof,setProof]=useState({ticket:"",demoCode:""})
  const [error,setError]=useState("")
  const [pending,setPending]=useState(false)
  return <form onSubmit={async e=>{
    e.preventDefault()
    const fields=new FormData(e.currentTarget)
    if(proof.ticket){
      await perform("register",{...Object.fromEntries(fields),private:fields.has("private"),ticket:proof.ticket})
      return
    }
    setError("")
    setPending(true)
    try{setProof(await api("challenge",{contact:fields.get("contact")}))}
    catch(err){setError((err as Error).message)}
    finally{setPending(false)}
  }}>
    <h2>Регистрация</h2>
    <p>Локальный режим. Используйте вымышленные данные.</p>
    <label>Телефон или почта<input name="contact" required placeholder="buyer@example.test" readOnly={pending||!!proof.ticket}/></label>
    {proof.ticket&&<>
      <p>Тестовый код на 5 минут · <b>{proof.demoCode}</b></p>
      <button type="button" onClick={()=>setProof({ticket:"",demoCode:""})}>Изменить контакт или запросить код</button>
      <label>Код подтверждения<input name="code" inputMode="numeric" pattern="[0-9]{6}" required/></label>
      <label>Имя пользователя<input name="username" required pattern="[a-zA-Z0-9_]{3,30}" placeholder="Латиница, цифры и _" minLength={3} maxLength={30}/></label>
      <label>Пароль<input name="password" type="password" required minLength={8} maxLength={128} autoComplete="new-password" placeholder="Минимум 8 символов"/></label>
      <label>Аватар <select name="avatar">{["⭐","🪐","🌙","🌿","🦊","🐼"].map(a=><option key={a}>{a}</option>)}</select></label>
      <label><input type="checkbox" name="private"/> Скрыть аватар от других пользователей</label>
    </>}
    {error&&<p role="alert">{error}</p>}
    <button className="primary" disabled={pending||busy}>{proof.ticket?"Создать аккаунт":"Получить тестовый код"}</button>
  </form>
}
