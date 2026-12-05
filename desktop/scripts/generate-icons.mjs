import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {Resvg} from '@resvg/resvg-js';
const root=fileURLToPath(new URL('../',import.meta.url));
const svg=await fs.readFile(path.join(root,'assets/paper.svg'),'utf8');
await fs.mkdir(path.join(root,'assets'),{recursive:true});
const sizes=[16,24,32,48,64,128,256];
const images=sizes.map(size=>new Resvg(svg,{fitTo:{mode:'width',value:size}}).render().asPng());
const header=Buffer.alloc(6+sizes.length*16);
header.writeUInt16LE(1,2);
header.writeUInt16LE(sizes.length,4);
let offset=header.length;
for(let i=0;i<sizes.length;i++){
  const entry=6+i*16;
  header[entry]=header[entry+1]=sizes[i]===256?0:sizes[i];
  header.writeUInt16LE(1,entry+4);
  header.writeUInt16LE(32,entry+6);
  header.writeUInt32LE(images[i].length,entry+8);
  header.writeUInt32LE(offset,entry+12);
  offset+=images[i].length;
}
await fs.writeFile(path.join(root,'assets/paper.ico'),Buffer.concat([header,...images]));
await fs.writeFile(path.join(root,'assets/paper.png'),images.at(-1));
await fs.writeFile(path.join(root,'assets/paper-preview.png'),new Resvg(svg,{fitTo:{mode:'width',value:512}}).render().asPng());
console.log(JSON.stringify({icon:'assets/paper.ico',frames:sizes,source:'assets/paper.svg'}));
