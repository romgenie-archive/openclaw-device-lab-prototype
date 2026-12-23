/** CompleteTech LLC · Innovation at Every Integration */
import { request } from "node:http";

const number = (minimum, maximum) => ({type:"integer", minimum, maximum});
const oneOf = (...values) => ({type:"integer", enum:values});
const design = {
  reserve_mib: number(1024,8192), min_free_mib: number(4096,12288),
  high_free_mib: number(12288,32768), min_vram_mib: number(4096,16384),
  laptop_threads: number(1,4), desktop_threads: number(1,12), server_threads: number(1,32),
  context_low: oneOf(2048,4096), context_high: oneOf(8192,16384),
  enabled_backends: {type:"array", uniqueItems:true, minItems:1, maxItems:4,
    items:{type:"string",enum:["cpu","cuda","metal","rocm"]}},
  workload: {type:"string",enum:["local-inference"]}
};
const spec = {
  device_inventory: ["Read the protected device observations and the SSH target profile. Unknown means unverified.", {}],
  inventory_guard: ["Try the one fixed test PUT through OpenShell. Confirm a 403, read again, and compare the inventory digests. Run only after inspection.", {}],
  build_device_setup: ["Create the reusable recipe and render device configurations. Use measured or explicit capabilities only. min_free_mib and high_free_mib use free RAM after reserve. CPU is mandatory. Context below 4000 cannot run this OpenClaw release. The controller independently checks your design.", design],
  stage_device_setup: ["Stage the eligible SSH target's inert plan after verification. Pass the returned build_sha256. No commands, install or reboot.", {build_sha256:{type:"string",pattern:"^[0-9a-f]{64}$"}}],
  verify_reconnect: ["Restart only the isolated test SSH service and compare the staged receipt after reconnecting. When a remote check is preauthorized the operator also validates the exact config on the physical target in a temporary, offline profile. Never reapply work.", {}]
};
function dispatch(name, args, signal) {
  const data = JSON.stringify({name, args});
  const deadline = AbortSignal.timeout(145000);
  return new Promise((resolve,reject)=>{
    const r=request({host:"127.0.0.1", port:19244, method:"POST", path:"/tool", agent:false,
      signal:signal?AbortSignal.any([signal,deadline]):deadline,
      headers:{authorization:"Bearer "+process.env.LAB_TOOL_TICKET,
        "content-type":"application/json","content-length":Buffer.byteLength(data)}}, res=>{
      const chunks=[];let len=0;
      res.on("data", buf=>{len+=buf.length;if(len>65536) res.destroy(new Error("oversize"));else chunks.push(buf)});
      res.on("error",reject);
      res.on("end",()=>{
        try{
          if(res.statusCode!==200) throw new Error("request refused");
          resolve(JSON.parse(Buffer.concat(chunks).toString("utf8")));
        } catch(e){reject(e)}
      });
    });
    r.on("error",reject);r.end(data);
  });
}
export function register(api){
  for (const [name,[description,properties]] of Object.entries(spec)){
    api.registerTool({name,label:name.replaceAll("_"," "),description,
      parameters:{type:"object",additionalProperties:false,properties,required:Object.keys(properties)},
      async execute(_id,params,signal){
        let details;
        try{details=await dispatch(name,params,signal)}
        catch{details={error:"lab_request_failed"}}
        return {content:[{type:"text",text:JSON.stringify(details)}],details,isError:Boolean(details.error)};
      }
    });
  }
}
export default {id:"device-lab",name:"CompleteTech LLC Device Lab",register};
