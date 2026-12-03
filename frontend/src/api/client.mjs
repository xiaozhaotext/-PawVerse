export async function api(path, options={}) {
 const response=await fetch('/api'+path,{credentials:'same-origin',...options,headers:{...(options.body && !(options.body instanceof FormData)?{'Content-Type':'application/json'}:{}),...options.headers}})
 const data=await response.json().catch(()=>({detail:'服务返回格式异常'}))
 if(!response.ok)throw new Error(typeof data.detail==='string'?data.detail: '请检查输入内容是否完整、格式是否正确')
 return data
}
export const json=(method,body)=>({method,body:JSON.stringify(body)})
