<script setup lang="ts">
import {onMounted,onBeforeUnmount,watch,ref} from 'vue'
import * as THREE from 'three'
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js'
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js'
const props=defineProps<{url:string;color?:string;action?:string}>()
const host=ref<HTMLDivElement>(),message=ref('正在布置家园…')
let renderer:THREE.WebGLRenderer,scene:THREE.Scene,camera:THREE.PerspectiveCamera,controls:OrbitControls,pet:THREE.Group|undefined,bow:THREE.Group|undefined,mixer:THREE.AnimationMixer|undefined,frame=0,observer:ResizeObserver,disposed=false,loadId=0,last=0,actionStart=0
function disposeObject(object:THREE.Object3D){object.traverse((child:any)=>{child.geometry?.dispose();const materials=Array.isArray(child.material)?child.material:[child.material];materials.forEach((m:any)=>{if(m){Object.values(m).forEach((v:any)=>{if(v?.isTexture)v.dispose()});m.dispose()}})})}
function dress(){if(!pet)return;if(bow){pet.remove(bow);disposeObject(bow)}bow=new THREE.Group();if(!props.color)return;const material=new THREE.MeshStandardMaterial({color:props.color,roughness:.7});for(const side of [-1,1]){const m=new THREE.Mesh(new THREE.SphereGeometry(.13,16,12),material);m.scale.set(1,.65,.45);m.position.x=side*.11;bow.add(m)}const knot=new THREE.Mesh(new THREE.SphereGeometry(.065,12,12),material);bow.add(knot);bow.position.set(0,.93,.47);pet.add(bow)}
async function load(){const id=++loadId;if(!props.url){message.value='请先在模型管理中建立或导入一个模型';return}message.value='正在迎接小伙伴…';try{const gltf=await new GLTFLoader().loadAsync(props.url);if(disposed||id!==loadId){disposeObject(gltf.scene);return}if(pet){scene.remove(pet);disposeObject(pet)}pet=new THREE.Group();const model=gltf.scene;const box=new THREE.Box3().setFromObject(model),size=box.getSize(new THREE.Vector3()),center=box.getCenter(new THREE.Vector3());const scale=1.8/Math.max(size.x,size.y,size.z,.001);model.scale.setScalar(scale);model.position.set(-center.x*scale,-box.min.y*scale,-center.z*scale);pet.add(model);scene.add(pet);mixer=new THREE.AnimationMixer(model);if(gltf.animations[0])mixer.clipAction(gltf.animations[0]).play();dress();message.value=''}catch{message.value='模型加载失败，请检查 GLB 文件或重新建立预制模型'}}
function snapshot(){if(!renderer)return Promise.reject(new Error('3D 场景尚未就绪'));renderer.render(scene,camera);return new Promise<Blob>((resolve,reject)=>renderer.domElement.toBlob(b=>b?resolve(b):reject(new Error('截图失败')),'image/png'))}
defineExpose({snapshot})
watch(()=>props.url,()=>{if(scene)load()});watch(()=>props.color,dress);watch(()=>props.action,()=>{actionStart=performance.now()})
onMounted(()=>{try{
 scene=new THREE.Scene();scene.background=new THREE.Color('#f4e8ed');scene.fog=new THREE.Fog('#f4e8ed',9,19)
 camera=new THREE.PerspectiveCamera(40,1,.1,50);camera.position.set(3,2.5,4.7)
 renderer=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});renderer.setPixelRatio(Math.min(devicePixelRatio,1.5));renderer.shadowMap.enabled=true;renderer.outputColorSpace=THREE.SRGBColorSpace;host.value!.appendChild(renderer.domElement)
 renderer.domElement.addEventListener('webglcontextlost',(e)=>{e.preventDefault();message.value='图形上下文丢失，请刷新页面重试'})
 controls=new OrbitControls(camera,renderer.domElement);controls.target.set(0,.8,0);controls.enableDamping=true;controls.minDistance=2.5;controls.maxDistance=8;controls.maxPolarAngle=Math.PI/2.05
 scene.add(new THREE.HemisphereLight('#fff8ef','#bd9daa',2.6));const sun=new THREE.DirectionalLight('#fff6e5',3.5);sun.position.set(4,7,3);sun.castShadow=true;scene.add(sun)
 const floor=new THREE.Mesh(new THREE.CylinderGeometry(2.3,2.4,.16,64),new THREE.MeshStandardMaterial({color:'#e4d0d9',roughness:1}));floor.position.y=-.1;floor.receiveShadow=true;scene.add(floor)
 const rug=new THREE.Mesh(new THREE.CylinderGeometry(1.35,1.35,.025,64),new THREE.MeshStandardMaterial({color:'#fff4e8',roughness:1}));rug.position.y=.005;scene.add(rug)
 for(const [x,z] of [[-1.7,-1], [1.6,-1.2]]){const pot=new THREE.Mesh(new THREE.CylinderGeometry(.19,.14,.3,20),new THREE.MeshStandardMaterial({color:'#cd9b8e'}));pot.position.set(x,.15,z);scene.add(pot);for(let i=0;i<3;i++){const leaf=new THREE.Mesh(new THREE.SphereGeometry(.18,16,12),new THREE.MeshStandardMaterial({color:'#a8bd9d'}));leaf.scale.set(.6,1.8,.6);leaf.position.set(x+(i-1)*.12,.43+Math.abs(i-1)*.06,z);leaf.rotation.z=(i-1)*.45;scene.add(leaf)}}
 observer=new ResizeObserver(()=>{if(!host.value)return;const {width,height}=host.value.getBoundingClientRect();renderer.setSize(width,height);camera.aspect=width/Math.max(height,1);camera.updateProjectionMatrix()});observer.observe(host.value!)
 const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches
 function animate(t:number){if(disposed)return;frame=requestAnimationFrame(animate);const dt=Math.min((t-last)/1000,.05);last=t;mixer?.update(dt);controls.update();if(pet){const active=t-actionStart<2200&&!reduce;pet.position.y=active&&props.action?.startsWith('play')?Math.abs(Math.sin(t*.009))*.2:0;pet.rotation.z=active&&props.action?.startsWith('pet')?Math.sin(t*.008)*.08:0;pet.rotation.x=active&&props.action?.startsWith('feed')?.12:0;pet.scale.y=active&&props.action?.startsWith('rest')?.85:1}renderer.render(scene,camera)}frame=requestAnimationFrame(animate);load()
 }catch{message.value='当前浏览器无法启用 WebGL，请开启硬件加速或更换浏览器'}})
onBeforeUnmount(()=>{disposed=true;cancelAnimationFrame(frame);observer?.disconnect();controls?.dispose();mixer?.stopAllAction();if(scene)disposeObject(scene);renderer?.dispose();renderer?.forceContextLoss()})
</script>
<template><div class="stage" ref="host"><div class="stage-message" v-if="message">{{message}}</div></div></template>
