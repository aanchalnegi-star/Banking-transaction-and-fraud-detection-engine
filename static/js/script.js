function toggleSidebar(){document.getElementById("sidebar")?.classList.toggle("open");}
document.addEventListener("click",function(e){const sidebar=document.getElementById("sidebar");if(sidebar&&window.innerWidth<850&&!sidebar.contains(e.target)&&!e.target.closest(".menu-toggle"))sidebar.classList.remove("open");});
document.querySelectorAll("input[type=number]").forEach(input=>input.addEventListener("input",()=>{if(Number(input.value)<0)input.value="";}));
