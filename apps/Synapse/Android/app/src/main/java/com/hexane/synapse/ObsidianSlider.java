package com.hexane.synapse;
public final class ObsidianSlider extends android.widget.SeekBar {
 private final android.graphics.Paint p=new android.graphics.Paint(3);
 public ObsidianSlider(android.content.Context c){super(c);setMinimumHeight(dp(48));setPadding(dp(4),0,dp(4),0);setThumb(new android.graphics.drawable.ColorDrawable(0));setThumbOffset(0);setProgressDrawable(new android.graphics.drawable.ColorDrawable(0));}
 int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
 @Override protected synchronized void onDraw(android.graphics.Canvas c){float l=getPaddingLeft(),r=getWidth()-getPaddingRight(),h=Math.min(dp(36),getHeight()),y=(getHeight()-h)/2; p.setColor(0xff303030);c.drawRoundRect(l,y,r,y+h,h/2,h/2,p);float f=(getProgress()-getMin())/(float)Math.max(1,getMax()-getMin());p.setColor(isEnabled()?0xff83cfff:0xff666666);if(f>0)c.drawRoundRect(l,y,Math.min(r,l+Math.max(h,(r-l)*f)),y+h,h/2,h/2,p);}
}
