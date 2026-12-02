#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HapTune Studio 정식 HTML → 태블릿(안드로이드 · WebUSB) 판을 만든다.

  python make_haptune_tablet.py <REL-DWA_HapticTuningStudio_vX.Y.Z.html> [출력 폴더]

원본은 건드리지 않는다. 알고리즘 · 튜닝 코드는 그대로 두고 아래만 바꾼다.
  1. 연결 통로: Web Serial 과 같은 모양의 WebUSB(CP210x) 어댑터를 넣고, navigator.serial 대신 고른 통로(SER)를 본다
  2. 연결 중 화면 꺼짐 방지 (Wake Lock)
  3. 터치: 커서를 끄는 캔버스의 제스처 차단, 작은 버튼의 누르는 영역 확대
  4. 이름 · 버전: HapTune Studio Tablet vT (base GUI vX.Y.Z)
바꿀 자리를 정확히 찾지 못하면 멈춘다(원본이 달라진 것이므로 이 스크립트를 먼저 고친다).
이 스크립트에는 알고리즘이 없다. 만들어진 HTML 에는 알고리즘 전체가 들어 있으므로 공개 저장소에 올리지 않는다.
"""
import re, sys, os

TABLET_VER = "0.1.0"

ADAPTER = r'''/* ===== Tablet __TV__: WebUSB(CP210x) 통로 — Web Serial 과 같은 모양(getPorts · requestPort · port.open/readable/writable/getInfo/close) =====
 * 안드로이드 Chrome 의 Web Serial 은 USB 시리얼을 나열하지 않는다. CP210x 를 WebUSB 로 직접 연다 (Silicon Labs AN571:
 * IFC_ENABLE 0x00 · SET_BAUDRATE 0x1E · SET_LINE_CTL 0x03 · SET_MHS 0x07 · PURGE 0x12). HapTune Scope Mobile v0.2.2 에서 S26 Ultra · Tab S8 로 확인한 것과 같다 */
const USBSER=(()=>{
  if(!navigator.usb)return null;
  const VID=0x10C4,map=new WeakMap();
  class UsbPort{
    constructor(d){this.d=d;this.readable=null;this.writable=null;this.closed=true;}
    getInfo(){return {usbVendorId:this.d.vendorId,usbProductId:this.d.productId};}
    ctl(req,val,data){const s={requestType:"vendor",recipient:"interface",request:req,value:val||0,index:this.ifn};return data?this.d.controlTransferOut(s,data):this.d.controlTransferOut(s);}
    async open(o){
      const d=this.d,me=this;await d.open();
      try{
        if(!d.configuration)await d.selectConfiguration(1);
        const itf=d.configuration.interfaces[0];this.ifn=itf.interfaceNumber;await d.claimInterface(this.ifn);
        const eps=itf.alternate.endpoints,i=eps.find(e=>e.type==="bulk"&&e.direction==="in"),q=eps.find(e=>e.type==="bulk"&&e.direction==="out");
        if(!i||!q)throw new Error("bulk endpoint not found");
        this.epIn=i.endpointNumber;this.epOut=q.endpointNumber;
        await this.ctl(0x00,0x0001);
        const b=new Uint8Array(4);new DataView(b.buffer).setUint32(0,(o&&o.baudRate)||1000000,true);await this.ctl(0x1E,0,b);
        await this.ctl(0x03,0x0800);await this.ctl(0x07,0x0303);await this.ctl(0x12,0x000F);
      }catch(e){try{await d.close();}catch(_){}throw e;}
      this.closed=false;
      this.readable=new ReadableStream({
        async pull(c){
          for(;;){
            if(me.closed){try{c.close();}catch(_){}return;}
            let r;try{r=await d.transferIn(me.epIn,16384);}catch(e){if(me.closed){try{c.close();}catch(_){}return;}throw e;}
            if(me.closed)return;
            if(r.status==="stall"){await d.clearHalt("in",me.epIn);continue;}
            if(r.data&&r.data.byteLength){c.enqueue(new Uint8Array(r.data.buffer,r.data.byteOffset,r.data.byteLength));return;}
          }
        },
        cancel(){me.closed=true;}
      },{highWaterMark:0});
      this.writable=new WritableStream({write(ch){return d.transferOut(me.epOut,ch).then(()=>{});}});
    }
    async close(){this.closed=true;try{await this.ctl(0x00,0x0000);}catch(e){}try{await this.d.releaseInterface(this.ifn);}catch(e){}try{await this.d.close();}catch(e){}}
  }
  const wrap=d=>{let p=map.get(d);if(!p){p=new UsbPort(d);map.set(d,p);}return p;};
  return {usb:true,
    async getPorts(){return (await navigator.usb.getDevices()).filter(d=>d.vendorId===VID).map(wrap);},
    async requestPort(){return wrap(await navigator.usb.requestDevice({filters:[{vendorId:VID}]}));},      /* 필터는 늘 CP210x — 이 통로는 CH340 을 열지 못한다 */
    addEventListener(t,f){navigator.usb.addEventListener(t,f);}};
})();
/* 통로 고르기: 안드로이드는 WebUSB, PC(설치본 포함)는 Web Serial. 태블릿 Chrome 은 "데스크톱 사이트"라 UA 에 Android 가 없으므로
 * Windows · macOS 가 아닌 터치 기기도 안드로이드로 본다. 주소 끝에 #link=usb / #link=serial 로 강제할 수 있다 */
const TAB_PLAT=(navigator.userAgentData&&navigator.userAgentData.platform)||navigator.platform||"",
  TAB_ANDROID=/Android/.test(navigator.userAgent)||(!/Win|Mac/i.test(TAB_PLAT)&&(navigator.maxTouchPoints||0)>0),
  TAB_FORCE=(/[#&]link=(usb|serial)\b/.exec(location.hash||"")||[])[1]||"",
  WEBSER=navigator["serial"]||null,
  SER=TAB_FORCE==="usb"?USBSER:TAB_FORCE==="serial"?WEBSER:((USBSER&&(TAB_ANDROID||!WEBSER))?USBSER:(WEBSER||USBSER));
const SER_NAME=!SER?"none":SER.usb?"WebUSB (CP210x)":"Web Serial";
setTimeout(()=>{try{log("HapTune Studio Tablet v"+TABLET_VER+" (base GUI v"+VERSION+") · link "+SER_NAME+" · platform "+TAB_PLAT+" · touch "+(navigator.maxTouchPoints||0)+" · secure "+window.isSecureContext);}catch(e){}
  if(!SER){const b=document.createElement("div");b.id="tabNoLink";b.style.cssText="position:fixed;left:0;right:0;bottom:0;z-index:99;padding:8px 14px;background:#7a1f1a;color:#fff;font:600 13px/1.4 system-ui,sans-serif";
    b.textContent=(LANG_EN?"USB link unavailable here (secure context: ":"이 주소에서는 USB 연결을 쓸 수 없습니다 (secure context: ")+(window.isSecureContext?"yes":"no")+(LANG_EN?"). Open this file from http://localhost or an https address.":"). http://localhost 또는 https 주소로 열어야 합니다 — 모의 장치만 쓸 수 있습니다.");document.body.appendChild(b);}},0);
/* 연결 중 화면 꺼짐 방지: 화면이 꺼지면 타이머가 느려져 튜닝의 대기 · 응답 시간이 어긋난다 */
let tabWl=null;
setInterval(async()=>{try{
  if(link&&!tabWl&&document.visibilityState==="visible"&&navigator.wakeLock){tabWl=await navigator.wakeLock.request("screen");tabWl.addEventListener("release",()=>{tabWl=null;});}
  else if(!link&&tabWl){const w=tabWl;tabWl=null;await w.release();}
}catch(e){}},2000);
/* ===== Tablet 끝 ===== */
'''

CSS = r'''<style id="tabletcss">
/* Tablet __TV__: 커서 · 레벨선을 끄는 캔버스는 브라우저 제스처(스크롤 · 확대)를 막는다 */
#scWave,#cvShot{touch-action:none}
/* 터치 기기: 작은 글자 버튼의 누르는 영역만 키운다 (배치는 그대로) */
@media (pointer:coarse){.rst{position:relative}.rst::after{content:"";position:absolute;left:-6px;right:-6px;top:-12px;bottom:-12px}}
</style>
'''

def main():
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(2)
    src = sys.argv[1]
    outdir = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__)) + "/.."
    raw = open(src, "rb").read()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    m = re.search(r'^const VERSION="([0-9.]+)",CHANNEL="REL";$', s, re.M)
    assert m, "정식(REL) 파일의 VERSION 줄을 찾지 못했습니다"
    base = m.group(1)
    TV = TABLET_VER

    def rep(a, b, count=1):
        nonlocal s
        n = s.count(a)
        assert n == count, "바꿀 자리 %d곳(기대 %d): %s" % (n, count, a[:80])
        s = s.replace(a, b)

    # 0. 이름 · 버전
    rep('<meta name="app-version" content="%s"><meta name="app-name" content="DWA_HapticTuningStudio"><meta name="app-channel" content="REL"><title>HapTune Studio v%s [정식] · Haptic Design Lab</title>' % (base, base),
        '<meta name="app-version" content="%s"><meta name="app-name" content="HapTune_Studio_Tablet"><meta name="app-channel" content="REL"><meta name="base-version" content="%s"><title>HapTune Studio Tablet v%s (base v%s) · Haptic Design Lab</title>' % (TV, base, TV, base))
    rep('const VERSION="%s",CHANNEL="REL";' % base, 'const VERSION="%s",CHANNEL="REL";\nconst TABLET_VER="%s";   /* 태블릿 판 버전 — 알고리즘 · 리포트의 GUI 버전(VERSION)은 원본 그대로다 */' % (base, TV))
    rep('<span class="pname">HapTune Studio</span>', '<span class="pname">HapTune Studio <span style="font-weight:500;color:var(--s2)">Tablet</span></span>')
    rep('gui:VERSION,channel:CHANNEL,', 'gui:VERSION,channel:CHANNEL,tablet:TABLET_VER,')
    rep('F=C+"-DWA_HapticTuningStudio_v"+V+".html"', 'T="%s",F="HapTune_Studio_Tablet_v"+T+".html"' % TV)
    rep('e.textContent="GUI v"+V;', 'e.textContent="Tablet v"+T+" · GUI v"+V;')
    # 1. 연결 통로
    rep('navigator.serial', 'SER', 10)
    rep('const BOARD_USB=["10c4","1a86"],BOARD_CHIP=["CP2102","CH340"];', ADAPTER.replace("__TV__", TV) + 'const BOARD_USB=["10c4","1a86"],BOARD_CHIP=["CP2102","CH340"];')
    rep('"This browser does not support Web Serial (use Chrome or Edge)":"이 브라우저는 Web Serial 을 지원하지 않습니다 (Chrome 또는 Edge 사용)"',
        '"USB link unavailable (needs WebUSB or Web Serial on http://localhost or https)":"USB 연결을 쓸 수 없습니다 (WebUSB 또는 Web Serial · http://localhost 나 https 주소 필요)"')
    # 3. 터치 CSS
    rep('</head>\n<body>', CSS.replace("__TV__", TV) + '</head>\n<body>')

    name = "HapTune_Studio_Tablet_v%s.html" % TV
    out = os.path.join(outdir, name)
    data = s.replace("\n", "\r\n") if crlf else s
    open(out, "wb").write(data.encode("utf-8"))
    print("base GUI v%s → %s (%d bytes)" % (base, os.path.normpath(out), len(data.encode("utf-8"))))

if __name__ == "__main__":
    main()
