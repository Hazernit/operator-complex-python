/* X11 readback of a changing marker after each real RGB frame. Private Xvfb only. */
#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <stdint.h>
static Display *d;
static Window w;
static XImage *img;
static GC gc;
int start_view(void) {
  d = XOpenDisplay(NULL);
  if (!d) return -1;
  int i = DefaultScreen(d);
  if (DefaultDepth(d,i)!=24) return -2;
  XSetWindowAttributes a = {.override_redirect=True};
  w = XCreateWindow(d,RootWindow(d,i),0,0,640,360,0,24,InputOutput,
                    DefaultVisual(d,i),CWOverrideRedirect,&a);
  gc = XCreateGC(d,w,0,NULL);
  XStoreName(d,w,"OC RGB observer");
  XMapRaised(d,w);
  XSync(d,False);
  img = XCreateImage(d,DefaultVisual(d,i),24,ZPixmap,0,NULL,640,360,32,0);
  return img && img->bits_per_pixel==32 ? 0 : -3;
}
int present(char *bgra,int n) {
  img->data=bgra;
  XRaiseWindow(d,w);
  XPutImage(d,w,gc,img,0,0,0,0,640,360);
  unsigned long rgb=(0x381100+n)&0xFFFFFF;
  XSetForeground(d,gc,rgb);
  XDrawPoint(d,w,gc,0,0);
  XImage *check=XGetImage(d,w,0,0,1,1,AllPlanes,ZPixmap);
  if(!check) return -1;
  int ok=(XGetPixel(check,0,0)==rgb);
  XDestroyImage(check);
  return ok;
}
