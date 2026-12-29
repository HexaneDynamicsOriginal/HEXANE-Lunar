package com.hexane.synapse;

import android.content.Context;
import android.net.Uri;
import android.os.Handler;
import android.os.Looper;

import com.freerdp.freerdpcore.application.GlobalApp;
import com.freerdp.freerdpcore.application.SessionState;
import com.freerdp.freerdpcore.services.LibFreeRDP;

import java.lang.reflect.Proxy;

public final class NeuralRdp {

    public interface Events {
        void status(String message);
    }

    private final Context context;
    private final Events events;
    private final Handler main = new Handler(Looper.getMainLooper());

    private volatile long instance;
    private volatile boolean connected;
    private volatile boolean closing;
    private boolean releasing;
    private static boolean sessionBusy;
    private final java.util.concurrent.ExecutorService lifecycle =
        java.util.concurrent.Executors.newSingleThreadExecutor();
    private final java.util.concurrent.atomic.AtomicReference<String[]>
        login = new java.util.concurrent.atomic.AtomicReference<>();


    volatile RelayScreen relay;
    boolean relayUsb=false;
    String relaySize="1280x720";
    void relayMove(int px,int py){
        if(!isConnected())return;
        x=Math.max(0,Math.min(width-1,px));
        y=Math.max(0,Math.min(height-1,py));
        LibFreeRDP.sendCursorEvent(instance,(int)x,(int)y,0x0800);
    }
    private volatile int width = 1920;
    private volatile int height = 1080;

    private float x = 960;
    private float y = 540;

    private final String PIN;

    public NeuralRdp(Context context,String trustedPin, Events events) {
        if(trustedPin==null||!trustedPin.matches("[a-f0-9]{64}"))throw new IllegalArgumentException("Missing paired certificate");
        PIN=trustedPin;
        this.context = context.getApplicationContext();
        this.events = events;
    }

    private void status(String message) {
        main.post(() -> events.status(message));
    }

    public boolean isConnected() {
        return connected && !closing;
    }

    public void connect(String host, String username, String password) {

        if (instance != 0 || closing || releasing) return;

        if (sessionBusy) {
            status("Previous session still closing — retry shortly");
            return;
        }

        if (host == null || !host.matches("[0-9.]+")) {
            status("Laptop address unavailable");
            return;
        }

        sessionBusy = true;
        login.set(new String[]{username, password});


        Uri uri = new Uri.Builder()
            .scheme("freerdp")
            .encodedAuthority(relay!=null && relayUsb ? "127.0.0.1:13389" : host + ":3389")
            .appendPath("connect")
            .appendQueryParameter("size", relay==null?"1920x1080":relaySize)
            .appendQueryParameter("sec", "nla")
            .appendQueryParameter("clipboard", "-")
            .appendQueryParameter("audio-mode", "2")
            .build();

        SessionState session =
            GlobalApp.createSession(uri, context);

        instance = session.getInstance();

        if (instance == 0) {
            sessionBusy = false;
            login.set(null);
            status("Native session creation failed");
            return;
        }

        LibFreeRDP.UIEventListener listener =
            (LibFreeRDP.UIEventListener) Proxy.newProxyInstance(
                LibFreeRDP.UIEventListener.class.getClassLoader(),
                new Class<?>[]{LibFreeRDP.UIEventListener.class},
                (proxy, method, args) -> {

                    switch (method.getName()) {

                        case "OnAuthenticate":
                            StringBuilder u = (StringBuilder) args[0];
                            StringBuilder d = (StringBuilder) args[1];
                            StringBuilder p = (StringBuilder) args[2];

                            u.setLength(0);
                            d.setLength(0);
                            p.setLength(0);

                            String[] auth = login.get();
                            if (closing || auth == null) return false;
                            u.append(auth[0]);
                            p.append(auth[1]);
                            return true;

                        case "OnVerifyCertificateEx":
                        case "OnVerifiyCertificateEx":
                            String fingerprint =
                                String.valueOf(args[5])
                                    .replace(":", "")
                                    .replace(" ", "")
                                    .toLowerCase(java.util.Locale.ROOT);

                            boolean valid = PIN.equals(fingerprint);

                            if (!valid)
                                status("Certificate mismatch — rejected");

                            return valid && !closing ? 2 : 0;

                        case "OnVerifyChangedCertificateEx":
                            status("Certificate changed — rejected");
                            return 0;

                        case "OnGatewayAuthenticate":
                        case "OnExperimentalFeature":
                            return false;

                        case "OnGraphicsUpdate":
                            if(relay!=null&&!closing)relay.update(instance,(Integer)args[0],(Integer)args[1],(Integer)args[2],(Integer)args[3]);
                            return null;
                        case "OnSettingsChanged":
                        case "OnGraphicsResize":
                            width = Math.max(1, (Integer) args[0]);
                            height = Math.max(1, (Integer) args[1]);
                            if(relay!=null&&!closing)relay.resize(width,height,args.length>2?(Integer)args[2]:32);
                            return null;
                    }

                    if (method.getReturnType() == boolean.class)
                        return false;

                    if (method.getReturnType() == int.class)
                        return 0;

                    return null;
                }
            );

        session.setUIEventListener(listener);

        final long sessionId = instance;

        GlobalApp.registerSessionListener(
            sessionId,
            new GlobalApp.SessionEventListener() {

                public void onConnectionSuccess() {
                    if (instance != sessionId || releasing) return;
                    login.set(null);

                    if (closing) {
                        lifecycle.execute(() ->
                            LibFreeRDP.cancelConnection(sessionId));
                        return;
                    }

                    connected = true;
                    x = width / 2f;
                    y = height / 2f;
                    status("Connected — touchpad ready");
                }

                public void onConnectionFailure() {
                    finishSession(sessionId, "RDP connection failed");
                }

                public void onDisconnected() {
                    finishSession(sessionId, "Disconnected");
                }
            }
        );

        status("Connecting to laptop...");

        if (!LibFreeRDP.setConnectionInfo(context, instance, uri)) {
            finishSession(sessionId, "Invalid RDP configuration");
            return;
        }

        if (!LibFreeRDP.connect(instance))
            finishSession(sessionId, "Unable to start RDP connection");
    }

    public void move(float dx, float dy) {
        if (!isConnected()) return;

        x = Math.max(0, Math.min(width - 1, x + dx));
        y = Math.max(0, Math.min(height - 1, y + dy));

        LibFreeRDP.sendCursorEvent(
            instance, (int)x, (int)y, 0x0800
        );
    }

    public void click() {
        if (!isConnected()) return;

        LibFreeRDP.sendCursorEvent(
            instance, (int)x, (int)y, 0x9000
        );

        LibFreeRDP.sendCursorEvent(
            instance, (int)x, (int)y, 0x1000
        );
    }


    public void rightClick() {
        if (!isConnected()) return;
        LibFreeRDP.sendCursorEvent(
            instance, (int)x, (int)y, 0xA000);
        LibFreeRDP.sendCursorEvent(
            instance, (int)x, (int)y, 0x2000);
    }

    public void leftButton(boolean down) {
        if (!isConnected()) return;
        LibFreeRDP.sendCursorEvent(
            instance, (int)x, (int)y,
            down ? 0x9000 : 0x1000);
    }

    public void scroll(boolean up) {
        if (!isConnected()) return;
        LibFreeRDP.sendCursorEvent(
            instance, (int)x, (int)y,
            up ? 0x0278 : 0x0388);
    }



    private com.freerdp.freerdpcore.utils.KeyboardMapper mapper;

    private void virtualKey(int vk, boolean down) {
        if (!isConnected()) return;

        if (!LibFreeRDP.sendKeyEvent(instance, vk, down))
            status("Keyboard event rejected");
    }

    private com.freerdp.freerdpcore.utils.KeyboardMapper
        keyboardMapper() {

        if (mapper != null) return mapper;

        mapper = new com.freerdp.freerdpcore.utils.KeyboardMapper();
        mapper.init(context);

        mapper.reset(
            new com.freerdp.freerdpcore.utils.KeyboardMapper.KeyProcessingListener() {

                public void processVirtualKey(int vk, boolean down) {
                    virtualKey(vk, down);
                }

                public boolean isUnicodeInputSupported() {
                    return isConnected() &&
                        LibFreeRDP.isUnicodeInputSupported(instance);
                }

                public void processUnicodeKey(int unicode) {
                    if (!isConnected()) return;

                    if (isUnicodeInputSupported()) {
                        LibFreeRDP.sendUnicodeKeyEvent(
                            instance, unicode, true);
                        LibFreeRDP.sendUnicodeKeyEvent(
                            instance, unicode, false);
                    } else {
                        mapper.processUnicodeFallback(unicode);
                    }
                }

                public void processKeyAsUnicode(
                    int vk, int unicode, int modifiers) {

                    if (!isConnected()) return;

                    LibFreeRDP.sendKeyAsUnicodeEvent(
                        instance, vk, unicode, modifiers, true);

                    LibFreeRDP.sendKeyAsUnicodeEvent(
                        instance, vk, unicode, modifiers, false);
                }

                public void switchKeyboard(int type) {}
                public void modifiersChanged() {}
            }
        );

        return mapper;
    }

    public void key(int vk) {
        if (!isConnected()) return;

        if (vk >= 0x25 && vk <= 0x28)
            vk |= 0x100;

        virtualKey(vk, true);
        virtualKey(vk, false);
    }

    public void shortcut(int modifier, int vk) {
        if (!isConnected()) return;

        if (modifier == 0x11) modifier = 0xA2;
        if (modifier == 0x12) modifier = 0xA4;
        if (modifier == 0x10) modifier = 0xA0;

        virtualKey(modifier, true);

        try {
            key(vk);
        } finally {
            virtualKey(modifier, false);
        }
    }

    public void typeText(String text) {
        if (!isConnected()) return;

        keyboardMapper();

        for (int i=0; i<text.length(); i++) {
            char c = text.charAt(i);

            if (c == 10) {
                key(0x0D);
            } else {
                mapper.processUnicodeFallback(c);
            }
        }
    }

    private void finishSession(long id, String reason) {
        if (id == 0 || instance != id || releasing) return;

        releasing = true;
        connected = false;
        login.set(null);

        GlobalApp.unregisterSessionListener(id);

        lifecycle.execute(() -> {
            boolean freed = false;

            try {
                GlobalApp.freeSession(id);
                freed = true;
            } catch (RuntimeException error) {
                android.util.Log.e(
                    "NeuralRdp", "Session cleanup failed", error);
            }

            final boolean success = freed;

            main.post(() -> {
                if (!success) {
                    status("Cleanup failed — restart Synapse");
                    lifecycle.shutdown();
                    return;
                }

                instance = 0;
                releasing = false;
                sessionBusy = false;
                mapper = null;

                if (closing) {
                    lifecycle.shutdown();
                } else {
                    status(reason);
                }
            });
        });
    }

    public void close() {
        if (closing) return;

        if (isConnected()) leftButton(false);

        closing = true;
        connected = false;
        login.set(null);

        final long id = instance;

        if (id == 0) {
            lifecycle.shutdown();
            return;
        }

        if (releasing) return;

        // Keep the terminal event listener registered.
        // Native resources are released after a terminal event.
        lifecycle.execute(() -> {
            try {
                LibFreeRDP.cancelConnection(id);
            } catch (RuntimeException error) {
                android.util.Log.e(
                    "NeuralRdp", "Disconnect failed", error);
            }
        });
    }
}

