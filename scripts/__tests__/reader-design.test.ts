import { readFileSync } from 'node:fs';
import vm from 'node:vm';
import { describe, it, expect, vi } from 'vitest';
const page=()=>readFileSync('vendor/agents-radar/index.html','utf8');
class Element {
  tagName:string;className='';type='';textContent='';dataset:Record<string,string>={};children:any[]=[];onclick?:()=>void;attrs:Record<string,string>={};
  constructor(tag:string){this.tagName=tag.toUpperCase();}
  append(...items:any[]){this.children.push(...items);}appendChild(item:any){this.children.push(item);}
  setAttribute(key:string,value:string){this.attrs[key]=value;}
  classList={toggle:(key:string)=>{const tokens=new Set(this.className.split(' '));tokens.has(key)?tokens.delete(key):tokens.add(key);this.className=[...tokens].join(' ');},contains:(key:string)=>this.className.split(' ').includes(key)};
}
describe('Chinese-first editorial reader',()=>{
  it('has a light default, real mobile button and no terminal-font table styling',()=>{
    const html=page();expect(html.match(/<html\b[^>]*>/)?.[0]).toBe('<html lang="zh-CN" data-theme="light">');
    expect(/<button[^>]+id="mob-toggle"/.test(html)).toBe(true);
    expect(html).toContain('aria-controls="nav"');
    const style=html.match(/<style>([\s\S]*?)<\/style>/)![1];
    expect(style).not.toContain('Space Mono');expect(style).not.toContain('Editorial reading treatment');
    expect(style).toContain('100dvh');expect(style).toContain('prefers-reduced-motion');
    expect(html).toContain('往期小报');
  });
  it('uses light for invalid stored values and preserves a valid dark preference',()=>{
    for(const saved of ['bad','dark']){
      const root={dataset:{} as Record<string,string>},icon={textContent:''},label={textContent:''};
      const button={querySelector:(name:string)=>name==='.hdr-icon'?icon:label,setAttribute:vi.fn(),onclick:null as null|(()=>void)};
      const code=page().slice(page().indexOf('const htmlEl ='),page().indexOf('// ── Routing'));
      vm.runInNewContext(code,{document:{documentElement:root,getElementById:()=>button},localStorage:{getItem:()=>saved,setItem:vi.fn()}});
      expect(root.dataset.theme).toBe(saved==='dark'?'dark':'light');
      button.onclick!();expect(root.dataset.theme).toBe(saved==='dark'?'light':'dark');
      expect(label.textContent).toBe(saved==='dark'?'夜间阅读':'日间阅读');
    }
  });
  it('closes the mobile archive even when the current issue is selected again',async()=>{
    const sidebar={classList:{contains:()=>true,remove:vi.fn()},scrollTop:100};
    const toggle={setAttribute:vi.fn(),focus:vi.fn()};
    const fetch=vi.fn(),context={currentKey:'2026-12-12/ai-daily',location:{hash:'#2026-12-12/ai-daily'},history:{pushState:vi.fn()},fetch,document:{querySelectorAll:()=>[],getElementById:(id:string)=>id==='sidebar'?sidebar:toggle}};
    const html=page(),code=html.slice(html.indexOf('async function loadReport('),html.indexOf('function buildDateGroup('));
    await vm.runInNewContext(code+'\nloadReport("2026-12-12","ai-daily");',context);
    expect(sidebar.classList.remove).toHaveBeenCalledWith('open');
    expect(toggle.setAttribute).toHaveBeenCalledWith('aria-expanded','false');
    expect(toggle.focus).toHaveBeenCalled();expect(sidebar.scrollTop).toBe(0);
    expect(fetch).not.toHaveBeenCalled();
  });
  it('opens a single daily issue in one accessible date click',()=>{
    const load=vi.fn(),context={document:{createElement:(name:string)=>new Element(name),createTextNode:(text:string)=>({textContent:text})},LABELS:{'ai-daily':'AI 小报'},loadReport:load};
    const html=page(),code=html.slice(html.indexOf('function buildDateGroup('),html.indexOf('function buildNav('));
    vm.runInNewContext(code+'\nthis.group=buildDateGroup("2026-12-12",["ai-daily"],true);',context);
    const group=(context as any).group as Element,header=group.children[0] as Element;
    expect(header.tagName).toBe('BUTTON');expect(header.type).toBe('button');
    expect(header.children[0].textContent).toContain('12月12日');
    header.onclick!();expect(load).toHaveBeenCalledWith('2026-12-12','ai-daily');
  });
});
