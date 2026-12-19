import{$t as e,Cn as t,Mn as n,li as r,pi as i,ta as a,wn as o}from"./api-C069LRXa.js";var s={prefix:Math.floor(Math.random()*1e4),current:0},c=Symbol(`elIdInjection`),l=()=>r()?i(c,s):s,u=r=>{let i=l();!o&&i===s&&n(`IdInjection`,`Looks like you are using server rendering, you must provide a id provider to ensure the hydration process to be succeed
usage: app.provide(ID_INJECTION_KEY, {
  prefix: number,
  current: number,
})`);let c=e();return t(()=>a(r)||`${c.value}-id-${i.prefix}-${i.current++}`)};export{l as n,u as t};