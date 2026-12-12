import React, {useId} from "react"

const colors:Record<string,string[]> = {
  audio:["#eeeeff","#505376","#101128","#9296bd"],
  lamp:["#ffeece","#ffc064","#c85a12","#ffe7a5"],
  bag:["#dcefe9","#4e8377","#153e39","#8cb0a2"],
  cup:["#fce5e3","#db7869","#8e392d","#ffb5a2"],
  speaker:["#e7e7fa","#6863a8","#232145","#b9a7fb"],
  watch:["#e0efff","#506380","#111727","#92acc4"]
}
export default function Art({kind}:{kind:string}) {
  const id="g"+useId().replace(/[^a-zA-Z0-9]/g,"")
  if(kind.startsWith("data:image/"))return <div className="art"><img src={kind} alt="" style={{width:"100%",aspectRatio:"300/220",objectFit:"contain"}}/></div>
  const [bg,mid,dark,high]=colors[kind]
  const metal="url(#"+id+")"
  return <div className="art" style={{background:bg}}>
    <svg viewBox="0 0 300 220" aria-hidden="true">
      <defs>
        <linearGradient id={id} x2="95%" y2="35%">
          {[mid,high,mid,dark,mid].map((c,i)=><stop key={i} offset={i/4} stopColor={c}/>)}
        </linearGradient>
      </defs>
      <ellipse cx="153" cy="197" rx="60" ry="6" fill={dark} opacity=".22" style={{filter:"blur(5px)"}}/>
      <g transform="rotate(-14 150 110)" fill={metal}>
      {kind==="audio" && <>
        <path d="M66 138 Q51 22 150 22 Q248 22 234 138" stroke={dark} strokeWidth="19" fill="none"/>
        <path d="M66 132 Q51 16 150 16 Q248 16 234 132" stroke={metal} strokeWidth="15" fill="none"/>
        {[0,1].map(i=><g key={i} transform={i?"translate(300 0) scale(-1 1)":""}>
          <g transform="rotate(-15 86 143)">
          <rect x="76" y="101" width="46" height="93" rx="22" fill={dark}/>
          <rect x="50" y="98" width="52" height="94" rx="25"/>
          <rect x="56" y="106" width="37" height="78" rx="18" stroke={high}/>
          <path d="M74 130 Q76 144 87 145 Q76 147 74 160 Q72 147 62 145 Q72 144 74 130" fill="white"/>
          </g></g>)}
      </>}
      {kind==="watch" && <>
        <rect x="110" y="8" width="80" height="204" rx="27"/>
        <rect x="84" y="45" width="132" height="131" rx="34"/>
        <rect x="90" y="51" width="119" height="118" rx="30" fill="#12152a"/>
        <circle cx="150" cy="110" r="44" stroke="#38bdf8" strokeWidth="8" fill="none" strokeDasharray="230 80"/>
        <circle cx="150" cy="110" r="32" stroke="#ae86ff" strokeWidth="8" fill="none" strokeDasharray="150 80"/>
        <path d="M129 92 L150 110 L184 84" stroke="white" strokeWidth="5" fill="none"/>
      </>}
      {kind==="bag" && <>
        <rect x="121" y="15" width="58" height="46" rx="20" stroke={dark} strokeWidth="9" fill="none"/>
        <rect x="79" y="31" width="147" height="166" rx="43"/>
        <rect x="83" y="35" width="126" height="155" rx="38" fill={mid}/>
        <rect x="91" y="112" width="110" height="76" rx="17"/>
        <path d="M95 129H198" stroke={dark} strokeWidth="5"/>
        <path d="M143 61l16 16-16 16-16-16Z" fill="#eabf86"/>
      </>}
      {kind==="lamp" && <>
        <rect x="141" y="85" width="18" height="105"/>
        <ellipse cx="150" cy="186" rx="62" ry="12"/>
        <path d="M53 109a97 80 0 0 1 194 0Z"/>
        <ellipse cx="150" cy="109" rx="97" ry="10" fill={high}/>
        <ellipse cx="150" cy="110" rx="51" ry="6" fill="ivory"/>
      </>}
      {kind==="cup" && <>
        <rect x="104" y="32" width="92" height="166" rx="21"/>
        <rect x="105" y="12" width="90" height="40" rx="11" fill={dark}/>
        <path d="M105 46h90" stroke={high} strokeWidth="4"/>
        <circle cx="150" cy="107" r="12" fill="none" stroke="white" strokeWidth="2"/>
      </>}
      {kind==="speaker" && <>
        <rect x="44" y="50" width="212" height="124" rx="38"/>
        {[99,199].map(x=><g key={x}>
          <circle cx={x} cy="112" r="46" fill={dark} stroke={high} strokeWidth="2"/>
          <circle cx={x} cy="112" r="30"/>
          <circle cx={x} cy="112" r="21" fill={dark}/>
        </g>)}
      </>}
      </g>
    </svg>
  </div>
}
