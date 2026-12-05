// Authoring step: turn the installed KaiTi glyph into a font-independent SVG.
import fs from 'node:fs/promises';
import path from 'node:path';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {Resvg} from '@resvg/resvg-js';
const root=fileURLToPath(new URL('../',import.meta.url));
const font=process.env.PAPER_ICON_FONT||'C:/Windows/Fonts/simkai.ttf';
await fs.access(font);
const glyph=new Resvg('<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512"><text x="0" y="400" font-family="KaiTi" font-size="400" fill="white">纸</text></svg>',{
  font:{fontFiles:[font],loadSystemFonts:false,defaultFontFamily:'KaiTi'},
});
const box=glyph.getBBox();
assert.ok(box&&box.width>100&&box.height>100,'KaiTi glyph was not rendered');
const outlined=glyph.toString();
assert.ok(!/<text\b/.test(outlined)&&/<path\b/.test(outlined),'Glyph must be outlined');
const content=outlined.replace(/^[\s\S]*?<svg\b[^>]*>/,'').replace(/<\/svg>\s*$/,'');
const scale=356/Math.max(box.width,box.height);
const x=256-scale*(box.x+box.width/2);
const y=256-scale*(box.y+box.height/2);
const svg=`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512"><title>纸间商店 · 蓝底白色楷体纸字</title><rect x="8" y="8" width="496" height="496" rx="104" fill="#2563EB"/><g transform="translate(${x} ${y}) scale(${scale})">${content}</g></svg>\n`;
await fs.mkdir(path.join(root,'assets'),{recursive:true});
await fs.writeFile(path.join(root,'assets/paper.svg'),svg);
console.log(JSON.stringify({design:'blue background with white KaiTi 纸',background:'#2563EB',glyphOutlined:true,fontBundled:false}));
