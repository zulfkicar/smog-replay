export function currentFrame(times,clock=Date.now()){
 if(!times.length)throw Error('Empty frame archive');
 const day=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Karachi',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(clock));
 const same=times.map((v,i)=>({v,i})).filter(x=>x.v.slice(0,10)===day);
 const past=items=>items.filter(x=>Date.parse(x.v)<=clock).at(-1);
 const chosen=(same.length?(past(same)||same[0]):past(times.map((v,i)=>({v,i}))))||{i:0,v:times[0]};
 return {idx:chosen.i,day,note:same.length?(Date.parse(chosen.v)>clock?'Today · next archived forecast':'Today · archived frame'):'No frame for '+day+' PKT; showing '+chosen.v.slice(0,10)}
}
