// Table view of the catalogues, powered by DataTables (ordering, paging and page length).
// Searching and faceted filters stay in catalog.js because they are shared with the card view.
import DataTable from './datatables-bs5.js'
import {ctx} from './ui.js'
import {filters,pageSize,setPageSize} from './catalog.js'
const language={
 info:'Mostrando _START_–_END_ de _TOTAL_',infoEmpty:'Sin registros',infoFiltered:'',emptyTable:'Sin registros',zeroRecords:'Sin resultados',
 lengthMenu:'Por página _MENU_',lengthLabels:{'-1':'Todos'},thousands:'.',decimal:',',
 paginate:{first:'Primera',last:'Última',next:'Siguiente',previous:'Anterior'},
 aria:{orderable:': ordenar por esta columna',orderableReverse:': invertir el orden de esta columna',paginate:{first:'Primera página',last:'Última página',next:'Página siguiente',previous:'Página anterior',number:'Página '}}
}
export function mountTable(root=document){
 const table=root.querySelector('.catalog .tablebox[data-rows] table');if(!table)return null
 const k=ctx.page,size=pageSize(k),heads=[...table.tHead.rows[0].cells],keys=heads.map(th=>th.dataset.col)
 const index=Math.max(0,keys.indexOf(filters.order)),length=filters.all?-1:size
 const sizes=[...new Set([6,10,25,50,size])].sort((a,b)=>a-b)
 table.classList.add('table-striped','table-hover')
 const dt=new DataTable(table,{
  language,autoWidth:false,searching:false,pageLength:length,displayStart:filters.all?0:(filters.page-1)*size,
  lengthMenu:[...sizes,-1],
  // The heading also contains a help button, so only its label sorts.
  ordering:{handler:false,indicators:true},order:[[index,filters.desc?'desc':'asc']],
  columnDefs:[{targets:'_all',type:'string',orderSequence:['asc','desc']},{targets:keys.indexOf('actions'),orderable:false}],
  layout:{topStart:null,topEnd:null,bottomStart:['info','pageLength'],bottomEnd:'paging'}
 })
 heads.forEach((th,i)=>{if(keys[i]==='actions')return;th.classList.add('dt-orderable-asc','dt-orderable-desc');for(const b of th.querySelectorAll('.table-sort,.dt-column-order'))dt.order.listener(b,i)})
 dt.on('order',()=>{const [col,dir]=dt.order()[0]||[];if(col===undefined)return;filters.order=keys[col];filters.desc=dir==='desc'})
 dt.on('draw',()=>{filters.page=dt.page()+1})
 dt.on('length',(e,settings,n)=>{filters.all=n===-1;if(n>0)setPageSize(k,n)})
 return dt
}
