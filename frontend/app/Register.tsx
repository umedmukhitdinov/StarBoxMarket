import React,{useState} from "react"
import {ShieldCheck} from "lucide-react"
import {api} from "./client"

type Props={perform:(path:string,body:object)=>Promise<void>,busy:boolean,demo:boolean}
export default function Register({perform,busy,demo}:Props){
  const [phone,setPhone]=useState("+992")
  const [ticket,setTicket]=useState("")
  const [sample,setSample]=useState("")
  const [proof,setProof]=useState("")
  const [error,setError]=useState("")
  const [pending,setPending]=useState(false)
  async function submit(e:React.FormEvent<HTMLFormElement>){
    e.preventDefault()
    const fields=new FormData(e.currentTarget)
    setPending(true)
    setError("")
    try{
      if(proof)await perform("register",{...Object.fromEntries(fields),proof})
      else if(ticket){
        const result=await api("verify",{ticket,code:fields.get("code")})
        setProof(result.proof)
      }else{
        const result=await api("challenge",{contact:phone})
        setSample(result.demoCode||"")
        setTicket(result.ticket)
      }
    }catch(err){setError((err as Error).message)}
    finally{setPending(false)}
  }
  return <form className="registration" onSubmit={submit}>
    <div className="trust"><ShieldCheck size={30}/><b>Ваше доверие — наша ответственность.</b>Безопасность сделки — ваше спокойствие.</div>
    <div className="progress"><i/><i className={proof?"done":""}/></div>
    <small>Шаг {proof?2:1} из 2</small>
    <h2>{proof?"Создайте аккаунт":"Подтвердите телефон"}</h2>
    {!proof&&<label>Номер телефона<input type="tel" name="contact" autoComplete="tel" required value={phone} onChange={e=>setPhone(e.target.value)} readOnly={pending||!!ticket}/></label>}
    {demo&&!ticket&&<p>Тестовый режим. Используйте вымышленный номер. Код появится здесь.</p>}
    {ticket&&!proof&&<>
      <p>{sample?"Тестовый код · "+sample:"Мы отправили код по SMS на "+phone}</p>
      <label>Код подтверждения<input name="code" autoComplete="one-time-code" inputMode="numeric" pattern="[0-9]{4,10}" required/></label>
      <button type="button" disabled={pending} onClick={()=>{setTicket("");setError("")}}>Изменить номер или запросить код повторно</button>
    </>}
    {proof&&<>
      <label>Логин<input name="username" required pattern="[a-zA-Z0-9_]{3,30}" placeholder="Латиница, цифры и _" minLength={3} maxLength={30} autoComplete="username"/></label>
      <label>Пароль<input name="password" type="password" required minLength={8} maxLength={128} autoComplete="new-password" placeholder="Минимум 8 символов"/></label>
      <button type="button" onClick={()=>{setProof("");setTicket("")}}>Вернуться к телефону</button>
    </>}
    {error&&<p role="alert">{error}</p>}
    <button className="primary" disabled={pending||busy}>{proof?"Создать аккаунт":ticket?"Подтвердить код":demo?"Получить тестовый код":"Получить SMS"}</button>
  </form>
}
