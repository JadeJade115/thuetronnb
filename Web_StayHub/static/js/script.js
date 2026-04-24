<script>
let currentImg = 0;
const imgs = Array.from(document.querySelectorAll('.thumbnail'));
function showImg(src) {
    document.getElementById('mainRoomImg').src = src;
    imgs.forEach(img=> img.classList.remove('active'));
    imgs.find(img=>img.src===src).classList.add('active');
    currentImg = imgs.findIndex(img=>img.src===src);
}
function moveSlide(dir){
    currentImg = (currentImg + dir + imgs.length) % imgs.length;
    showImg(imgs[currentImg].src);
}
if (imgs.length>0) showImg(imgs[0].src);
</script>
