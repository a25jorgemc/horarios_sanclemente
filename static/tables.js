// Table view of the catalogues, powered by DataTables (ordering and the visible page).
// The pager below it is the one used by the card view.
// Searching and faceted filters stay in catalog.js because they are shared with the card view.
import DataTable from './datatables-bs5.js'
import {ctx} from './ui.js'
import {filters,pageSize,pagerMarkup} from './catalog.js'
const language={
 emptyTable:'Sin registros',zeroRecords:'Sin resultados',
 aria:{orderable:': ordenar por esta columna',orderableReverse:': invertir el orden de esta columna'}
}
export function mountTable(root=document){
 const table=root.querySelector('.catalog .tablebox[data-rows] table');if(!table)return null
 const k=ctx.page,size=pageSize(k),heads=[...table.tHead.rows[0].cells],keys=heads.map(th=>th.dataset.col)
 const index=Math.max(0,keys.indexOf(filters.order)),length=filters.all?-1:size
 table.classList.add('table-striped','table-hover')
 const dt=new DataTable(table,{
  language,autoWidth:false,searching:false,pageLength:length,displayStart:filters.all?0:(filters.page-1)*size,
  // The heading also contains a help button, so only its label sorts.
  ordering:{handler:false,indicators:true},order:[[index,filters.desc?'desc':'asc']],
  columnDefs:[{targets:'_all',type:'string',orderSequence:['asc','desc']},{targets:keys.indexOf('actions'),orderable:false}],
  layout:{topStart:null,topEnd:null,bottomStart:null,bottomEnd:null}
 })
 heads.forEach((th,i)=>{if(keys[i]==='actions')return;th.classList.add('dt-orderable-asc','dt-orderable-desc');for(const b of th.querySelectorAll('.table-sort,.dt-column-order'))dt.order.listener(b,i)})
 dt.on('order',()=>{const [col,dir]=dt.order()[0]||[];if(col===undefined)return;filters.order=keys[col];filters.desc=dir==='desc'})
 dt.on('draw',()=>{filters.page=dt.page()+1;const pager=table.closest('.panel').querySelector('.pager');if(pager)pager.outerHTML=pagerMarkup(k,dt.rows().count())})
 return dt
}
