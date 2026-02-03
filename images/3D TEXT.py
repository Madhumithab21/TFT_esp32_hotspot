from machine import Pin, SPI
from st7735 import TFT
import network, socket, time, gc, os

gc.collect()

# ================= TFT CONFIG =================
W, H = 128, 160
FRAME_DELAY = 0.12

spi = SPI(2, baudrate=16000000, polarity=0, phase=0,sck=Pin(14), mosi=Pin(13), miso=Pin(12))

tft = TFT(spi, 16, 17, 18)
tft.initr()
tft.rgb(True)

def show_frame(fname):
    with open(fname, "rb") as f:
        for y in range(H):
            tft._setwindowloc((0, y), (W - 1, y))
            tft._writedata(f.read(W * 2))

# ================= WIFI AP =================
ap = network.WLAN(network.AP_IF)
ap.active(True)
ap.config(essid="ESP32-TEXT3D", password="12345678")
print("WiFi:", ap.ifconfig()[0])

# ================= WEB PAGE =================
HTML = """HTTP/1.1 200 OK
Content-Type: text/html
Connection: close

<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>ESP32 3D Text</title>
<style>
body{font-family:Arial;text-align:center}
</style>
</head>
<body>

<h2>ESP32 3D Text Animation</h2>

<input id="txt" placeholder="Enter text" value="HELLO"><br><br>
<button onclick="play()">3D Rotate Text</button>

<canvas id="c" width="128" height="160" style="display:none"></canvas>

<script>
const W=128,H=160;

async function play(){
  let text=document.getElementById("txt").value;
  if(!text) return;

  const c=document.getElementById("c");
  const x=c.getContext("2d");

  for(let a=0;a<360;a+=15){
    x.clearRect(0,0,W,H);

    // fake 3D rotation
    let scale=Math.abs(Math.cos(a*Math.PI/180));
    let offset=20*scale;

    x.save();
    x.translate(W/2,H/2);
    x.scale(scale,1);
    x.rotate(a*Math.PI/180);

    // shadow
    x.fillStyle="gray";
    x.font="bold 28px Arial";
    x.fillText(text,-x.measureText(text).width/2+3,3);

    // main text
    x.fillStyle="white";
    x.fillText(text,-x.measureText(text).width/2,0);
    x.restore();

    // convert to RGB565
    let d=x.getImageData(0,0,W,H).data;
    let out=new Uint8Array(W*H*2);
    let j=0;

    for(let i=0;i<d.length;i+=4){
      let r=d[i]>>3,g=d[i+1]>>2,b=d[i+2]>>3;
      let rgb=(r<<11)|(g<<5)|b;
      out[j++]=rgb>>8;
      out[j++]=rgb&255;
    }

    await fetch("/frame?i="+a,{method:"POST",body:out});
  }
  alert("3D text animation sent!");
}
</script>
</body>
</html>
"""
# ================= SERVER =================
s=socket.socket()
s.bind(("",80))
s.listen(1)
print("Server running")

while True:
    conn,addr=s.accept()
    header=b""
    while not header.endswith(b"\r\n\r\n"):
        header+=conn.recv(1)

    if b"POST" in header:
        i=header.find(b"i=")
        idx=header[i+2:i+5].decode()

        size=0
        for l in header.split(b"\r\n"):
            if b"Content-Length" in l:
                size=int(l.split(b":")[1])

        fname="t"+idx+".bin"
        with open(fname,"wb") as f:
            while size>0:
                c=conn.recv(512)
                f.write(c)
                size-=len(c)

        conn.send(b"HTTP/1.1 200 OK\r\n\r\nOK")
        conn.close()

    else:
        conn.send(HTML)
        conn.close()

    files=sorted([f for f in os.listdir() if f.endswith(".bin")])
    for f in files:
        show_frame(f)
        time.sleep(FRAME_DELAY)
    gc.collect()
