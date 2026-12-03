// Original PawVerse stylized assets. No third-party pet models are used.
import * as THREE from '../frontend/node_modules/three/build/three.module.js';
import {GLTFExporter} from '../frontend/node_modules/three/examples/jsm/exporters/GLTFExporter.js';
import fs from 'node:fs/promises';
globalThis.FileReader=class{readAsArrayBuffer(blob){blob.arrayBuffer().then(b=>{this.result=b;this.onloadend?.()})}readAsDataURL(blob){blob.arrayBuffer().then(b=>{this.result='data:application/octet-stream;base64,'+Buffer.from(b).toString('base64');this.onloadend?.()})}};
const root=new URL('../assets/pets/',import.meta.url);await fs.mkdir(root,{recursive:true});
for(const species of ['cat','dog']){
 const scene=new THREE.Scene(),pet=new THREE.Group();pet.name='PawVersePet';scene.add(pet);
 const fur=new THREE.MeshStandardMaterial({color:species==='cat'?'#e5b68b':'#c69a72',roughness:.85}),cream=new THREE.MeshStandardMaterial({color:'#fff0d7',roughness:.8}),pink=new THREE.MeshStandardMaterial({color:'#dca1a6',roughness:.7}),dark=new THREE.MeshStandardMaterial({color:'#493b39',roughness:.35});
 function ball(name,x,y,z,sx,sy,sz,mat=fur){const m=new THREE.Mesh(new THREE.SphereGeometry(1,24,18),mat);m.name=name;m.position.set(x,y,z);m.scale.set(sx,sy,sz);m.castShadow=true;pet.add(m);return m}
 ball('Body',0,.65,0,.45,.6,.38);ball('Belly',0,.64,.28,.32,.42,.16,cream);
 for(const x of [-.27,.27]){ball('Foot'+x,x,.16,.22,.19,.16,.26,cream);ball('Arm'+x,x*1.5,.67,.11,.14,.32,.15)}
 ball('Head',0,1.45,.03,.59,.51,.46);
 for(const x of [-1,1]){
  if(species==='cat'){const ear=new THREE.Mesh(new THREE.ConeGeometry(.25,.5,3),fur);ear.name='Ear'+x;ear.position.set(x*.4,1.94,.02);ear.rotation.z=-x*.2;pet.add(ear);const inner=new THREE.Mesh(new THREE.ConeGeometry(.15,.31,3),pink);inner.position.set(x*.4,1.96,.10);inner.rotation.z=-x*.2;pet.add(inner)}
  else {const ear=ball('FloppyEar'+x,x*.54,1.43,-.02,.2,.43,.18);ear.rotation.z=x*.2}
  ball('Eye'+x,x*.22,1.5,.434,.055,.073,.032,dark);ball('EyeLight'+x,x*.22-.015,1.525,.462,.017,.021,.01,cream);
  ball('Cheek'+x,x*.12,1.29,.43,.16,.12,.10,cream);
 }
 ball('Nose',0,1.33,.54,.055,.042,.035,pink);
 const tail=new THREE.Mesh(new THREE.TorusGeometry(species==='cat'?.38:.18,.09,12,24,Math.PI*1.35),fur);tail.name='Tail';tail.position.set(.43,.56,-.25);tail.rotation.set(.5,.4,-.7);pet.add(tail);
 const rotations=[-.7,-.4,-.7].flatMap(z=>new THREE.Quaternion().setFromEuler(new THREE.Euler(.5,.4,z)).toArray());
 const track=new THREE.QuaternionKeyframeTrack('Tail.quaternion',[0,1,2],rotations);
 const clip=new THREE.AnimationClip('GentleTail',2,[track]);
 const exporter=new GLTFExporter();const output=await exporter.parseAsync(scene,{binary:true,animations:[clip]});
 await fs.writeFile(new URL(species+'.glb',root),Buffer.from(output));
 console.log(species,output.byteLength,'bytes');
}
