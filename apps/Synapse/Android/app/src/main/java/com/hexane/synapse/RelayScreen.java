package com.hexane.synapse;

import android.graphics.*;
import android.view.*;
import android.content.Context;
import com.freerdp.freerdpcore.services.LibFreeRDP;

final class RelayScreen extends View {
    private Bitmap pixels;
    private final Paint brush=new Paint(Paint.FILTER_BITMAP_FLAG);
    private final RectF bounds=new RectF();
    private final NeuralRdp session;
    private boolean held,failed,ended,dirty;
    private volatile boolean seen;
    private final Runnable error;
    private float scale;
    RelayScreen(Context ctx,NeuralRdp r,Runnable fail){
        super(ctx);session=r;error=fail;setBackgroundColor(Color.BLACK);
        setKeepScreenOn(true);setContentDescription("Relay desktop. Tap or drag to control the laptop.");
    }
    private void fail(){
        if(!failed){failed=true;post(error);}
    }
    synchronized void resize(int w,int h,int bits){
        if(ended||failed)return;
        if(w<1||h<1||w>4096||h>4096||(long)w*h>8500000){fail();return;}
        try{
            pixels=Bitmap.createBitmap(w,h,bits>16?Bitmap.Config.ARGB_8888:Bitmap.Config.RGB_565);
            pixels.setHasAlpha(false);seen=false;dirty=false;
        }catch(OutOfMemoryError e){fail();}
    }
    synchronized void update(long id,int x,int y,int w,int h){
        if(ended||failed||pixels==null||id==0||x<0||y<0||w<=0||h<=0||
           w>pixels.getWidth()-x||h>pixels.getHeight()-y)return;
        LibFreeRDP.updateGraphics(id,pixels,x,y,w,h);
        seen=true;
        if(!dirty){dirty=true;postInvalidate();}
    }
    boolean ready(){return seen;}
    synchronized String receivedSize(){return pixels==null?"":pixels.getWidth()+" × "+pixels.getHeight();}
    private int lastX=-1,lastY=-1;
    synchronized void end(){ended=true;pixels=null;setKeepScreenOn(false);}
    @Override protected synchronized void onDraw(Canvas c){
        dirty=false;
        if(pixels==null||!seen)return;
        int w=getWidth(),h=getHeight();
        scale=Math.min((float)w/pixels.getWidth(),(float)h/pixels.getHeight());
        float a=pixels.getWidth()*scale/2,b=pixels.getHeight()*scale/2;
        bounds.set(w/2f-a,h/2f-b,w/2f+a,h/2f+b);
        c.drawBitmap(pixels,null,bounds,brush);
    }
    @Override public boolean onTouchEvent(MotionEvent e){
        if(ended||!seen||scale<=0||!session.isConnected())return false;
        int action=e.getActionMasked();
        if(action==MotionEvent.ACTION_CANCEL||e.getPointerCount()>1){
            if(held)session.leftButton(false);held=false;return true;
        }
        if(action==MotionEvent.ACTION_DOWN&&!bounds.contains(e.getX(),e.getY()))return false;
        if(!held&&action!=MotionEvent.ACTION_DOWN)return true;
        int nx=(int)((e.getX()-bounds.left)/scale),ny=(int)((e.getY()-bounds.top)/scale);
        if(action!=MotionEvent.ACTION_MOVE||nx!=lastX||ny!=lastY){
            session.relayMove(nx,ny);lastX=nx;lastY=ny;
        }
        if(action==MotionEvent.ACTION_DOWN){held=true;session.leftButton(true);}
        if(action==MotionEvent.ACTION_UP){held=false;session.leftButton(false);performClick();}
        return true;
    }
    @Override public boolean performClick(){super.performClick();return true;}
}
