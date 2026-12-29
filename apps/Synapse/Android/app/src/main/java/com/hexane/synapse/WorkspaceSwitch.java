package com.hexane.synapse;
public final class WorkspaceSwitch extends android.widget.Switch {
    public WorkspaceSwitch(android.content.Context c){super(c);setShowText(false);setThumbTintList(null);setTrackTintList(null);setSwitchMinWidth(dp(82));setSwitchPadding(dp(10));setSplitTrack(false);setThumbDrawable(new android.graphics.drawable.ColorDrawable(0){public int getIntrinsicWidth(){return dp(36);}public int getIntrinsicHeight(){return dp(36);}});setTrackDrawable(new Track());setMinHeight(dp(48));}
    int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    final class Track extends android.graphics.drawable.Drawable {
        android.graphics.Paint p=new android.graphics.Paint(3);
        public int getIntrinsicWidth(){return dp(82);}public int getIntrinsicHeight(){return dp(36);}
        public boolean isStateful(){return true;}protected boolean onStateChange(int[] state){invalidateSelf();return true;}
        public void draw(android.graphics.Canvas c){boolean on=isChecked();c.save();c.translate(getBounds().left,getBounds().top);c.scale(getBounds().width()/82f,getBounds().height()/36f);p.setColor(on?0xff83cfff:0xff303030);c.drawRoundRect(0,0,82,36,18,18,p);float x=on?64:18;p.setColor(on?0xff101820:0xff777777);c.drawCircle(x,18,13,p);p.setColor(on?0xff101820:0xffdddddd);p.setTypeface(android.graphics.Typeface.DEFAULT_BOLD);p.setTextSize(11);p.setTextAlign(android.graphics.Paint.Align.CENTER);c.drawText(on?"ON":"OFF",on?27:55,22,p);p.setColor(on?0xff83cfff:0xff222222);p.setStrokeWidth(2);p.setStrokeCap(android.graphics.Paint.Cap.ROUND);if(on){c.drawLine(x-5,18,x-1,22,p);c.drawLine(x-1,22,x+6,14,p);}else{c.drawLine(x-4,14,x+4,22,p);c.drawLine(x+4,14,x-4,22,p);}c.restore();}
        public void setAlpha(int a){}public void setColorFilter(android.graphics.ColorFilter f){}public int getOpacity(){return android.graphics.PixelFormat.TRANSLUCENT;}
    }
}
