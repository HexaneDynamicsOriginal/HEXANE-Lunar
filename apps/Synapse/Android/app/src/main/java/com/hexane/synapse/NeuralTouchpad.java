package com.hexane.synapse;

import android.content.Context;
import android.view.MotionEvent;
import android.view.View;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Color;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;

public class NeuralTouchpad extends View {

    private NeuralRdp rdp;
    private float sensitivity = 1.0f;
    private boolean naturalScroll = true;

    public void configure(float speed, boolean natural) {
        sensitivity = Math.max(0.5f, Math.min(2.5f, speed));
        naturalScroll = natural;
    }

    private final Paint paint = new Paint(3);
    private final Handler handler =
        new Handler(Looper.getMainLooper());

    private float lastX, lastY, distance, scrollDelta;
    private long started;
    private int maxFingers;
    private boolean dragging, active;
    private String gesture = "Ready";

    private final Runnable hold = () -> {
        if (active && maxFingers == 1 &&
            distance < dp(10) &&
            rdp != null && rdp.isConnected()) {
            dragging = true;
            rdp.leftButton(true);
            gesture = "Dragging";
            invalidate();
        }
    };

    public NeuralTouchpad(Context context) {
        super(context);
        setClickable(true);
        setContentDescription("Neural Control touchpad");
    }

    public void setRdp(NeuralRdp rdp) {
        this.rdp = rdp;
    }

    private float dp(float n) {
        return n * getResources()
            .getDisplayMetrics().density;
    }

    private float cx(MotionEvent e, int skip) {
        float total = 0;
        int count = 0;
        for (int i=0; i<e.getPointerCount(); i++) {
            if (i == skip) continue;
            total += e.getX(i);
            count++;
        }
        return count == 0 ? lastX : total/count;
    }

    private float cy(MotionEvent e, int skip) {
        float total = 0;
        int count = 0;
        for (int i=0; i<e.getPointerCount(); i++) {
            if (i == skip) continue;
            total += e.getY(i);
            count++;
        }
        return count == 0 ? lastY : total/count;
    }

    private void releaseDrag() {
        if (dragging && rdp != null)
            rdp.leftButton(false);
        dragging = false;
    }

    @Override
    
protected void onDraw(Canvas canvas) {

        super.onDraw(canvas);

        float cx = getWidth()/2f;
        float cy = getHeight()/2f;

        paint.setStyle(Paint.Style.STROKE);
        paint.setStrokeWidth(dp(1));
        paint.setColor(Color.parseColor("#29485C"));

        canvas.drawCircle(cx,cy-dp(18),dp(24),paint);
        canvas.drawCircle(cx,cy-dp(18),dp(16),paint);
        canvas.drawCircle(cx,cy-dp(18),dp(8),paint);

        paint.setStyle(Paint.Style.FILL);
        paint.setTextAlign(Paint.Align.CENTER);
        paint.setTextSize(dp(14));
        paint.setColor(Color.parseColor("#91D5FF"));

        canvas.drawText("Touchpad",cx,cy+dp(28),paint);

        paint.setTextSize(dp(11));
        paint.setColor(Color.parseColor("#60798B"));

        canvas.drawText(
            gesture,cx,getHeight()-dp(22),paint);
    }


    @Override
    public boolean onTouchEvent(MotionEvent e) {

        switch (e.getActionMasked()) {

            case MotionEvent.ACTION_DOWN:
                getParent().requestDisallowInterceptTouchEvent(true);
                active = true;
                maxFingers = 1;
                distance = scrollDelta = 0;
                started = SystemClock.uptimeMillis();
                lastX = e.getX();
                lastY = e.getY();
                gesture = "Touch detected";
                handler.postDelayed(hold, 500);
                break;

            case MotionEvent.ACTION_POINTER_DOWN:
                handler.removeCallbacks(hold);
                releaseDrag();

                maxFingers = Math.max(
                    maxFingers, e.getPointerCount());

                lastX = cx(e, -1);
                lastY = cy(e, -1);
                scrollDelta = 0;
                gesture = "Multi-touch";
                break;

            case MotionEvent.ACTION_POINTER_UP:
                handler.removeCallbacks(hold);
                lastX = cx(e, e.getActionIndex());
                lastY = cy(e, e.getActionIndex());
                break;

            case MotionEvent.ACTION_MOVE:
                float x = cx(e, -1);
                float y = cy(e, -1);

                float dx = x - lastX;
                float dy = y - lastY;

                lastX = x;
                lastY = y;

                distance += Math.hypot(dx, dy);

                if (distance >= dp(10))
                    handler.removeCallbacks(hold);

                if (e.getPointerCount() == 2 &&
                    maxFingers == 2) {

                    scrollDelta += dy;
                    gesture = "Scrolling";

                    while (Math.abs(scrollDelta) >= dp(24)) {
                        boolean up = scrollDelta < 0;

                        if (rdp != null)
                            rdp.scroll(naturalScroll ? !up : up);

                        scrollDelta += up
                            ? dp(24) : -dp(24);
                    }

                } else if (e.getPointerCount() == 1 &&
                           maxFingers == 1) {

                    if (rdp != null)
                        rdp.move(dx * sensitivity, dy * sensitivity);

                    gesture = dragging
                        ? "Dragging" : "Pointer movement";
                }

                break;

            case MotionEvent.ACTION_UP:
                handler.removeCallbacks(hold);
                active = false;

                if (dragging) {
                    releaseDrag();
                    gesture = "Released";

                } else if (distance < dp(10) &&
                    SystemClock.uptimeMillis()-started < 350) {

                    if (maxFingers == 1) {
                        performClick();
                        if (rdp != null) rdp.click();
                        gesture = "Left click";

                    } else if (maxFingers == 2) {
                        if (rdp != null) rdp.rightClick();
                        gesture = "Right click";
                    }

                } else {
                    gesture = "Ready";
                }
                break;

            case MotionEvent.ACTION_CANCEL:
                handler.removeCallbacks(hold);
                active = false;
                releaseDrag();
                gesture = "Ready";
                break;
        }

        invalidate();
        return true;
    }

    @Override
    protected void onDetachedFromWindow() {
        handler.removeCallbacks(hold);
        active = false;
        releaseDrag();
        super.onDetachedFromWindow();
    }

    @Override
    public boolean performClick() {
        super.performClick();
        return true;
    }
}

