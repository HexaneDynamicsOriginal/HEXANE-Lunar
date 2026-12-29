package com.hexane.synapse;
import android.app.Activity; import android.os.*; import android.content.*; import android.graphics.Color; import android.graphics.Typeface; import android.graphics.drawable.GradientDrawable; import android.view.*; import android.widget.*;

public class MainActivity extends Activity {
    private android.app.Dialog relayDialog;
    private void relayClose(){if(relayDialog!=null)relayDialog.dismiss();}
    private void relayButton(LinearLayout card){
        Button launch=motionButton();
        launch.setText("Relay   ·   Second display");
        launch.setOnClickListener(v->relayOpen());
        addButton(card,launch);
    }
    private void relayOpen(){
        if(relayDialog!=null||activeNeuralDialog!=null)return;
        final String host=neuralHost();
        final Link peer=link;
        if(host==null||peer==null){
            Toast.makeText(this,"Connect to your laptop first",Toast.LENGTH_LONG).show();return;
        }
        final String pin=pairedRdp();
        if(pin.isEmpty())return;
        final int previousRotation=getRequestedOrientation();
        android.app.Dialog dialog=new android.app.Dialog(this,android.R.style.Theme_Material_NoActionBar_Fullscreen);
        dialog.getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        FrameLayout frame=new FrameLayout(this);
        frame.setBackgroundColor(Color.BLACK);
        ScrollView scroll=new ScrollView(this);
        LinearLayout form=new LinearLayout(this);
        form.setOrientation(LinearLayout.VERTICAL);
        form.setPadding(dp(24),dp(20),dp(24),dp(20));
        scroll.addView(form);
        TextView title=neuralLabel("RELAY   /   Second display",22,Color.WHITE);
        title.setTypeface(null,Typeface.BOLD);
        form.addView(title);
        TextView help=neuralLabel("Enable Relay in Synapse on your laptop first. For a wider view, rotate before opening Relay. Back ends the session.",14,0xffb8c4d0);
        help.setPadding(0,dp(10),0,dp(10));form.addView(help);
        EditText user=new EditText(this), pass=new EditText(this);
        user.setHint("RDP username");pass.setHint("RDP password");
        for(EditText field:new EditText[]{user,pass}){
            field.setSingleLine(true);field.setSaveEnabled(false);
            field.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);
            form.addView(field);
        }
        pass.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD);
        try{
            org.json.JSONObject saved=new NeuralCredentials(this,fingerprint+pin).load();
            if(saved!=null){user.setText(saved.optString("username"));pass.setText(saved.optString("password"));}
        }catch(Exception ignored){}
        SharedPreferences prefs=getSharedPreferences("relay_speed",MODE_PRIVATE);
        CheckBox fastMode=new CheckBox(this);
        fastMode.setText("Fast   ·   1024 × 640 instead of 1280 × 720");
        fastMode.setChecked(prefs.getBoolean("fast",true));
        form.addView(fastMode);
        CheckBox wire=new CheckBox(this);
        wire.setText("USB video   ·   requires laptop --usb mode");
        wire.setChecked(false);
        form.addView(wire);
        final android.net.wifi.WifiManager.WifiLock[] boost={null};
        Button start=neuralButton("Connect",true);
        Button close=neuralButton("Close",false);
        addButton(form,start);addButton(form,close);
        close.setOnClickListener(v->dialog.dismiss());
        TextView status=neuralLabel("Checking laptop…",16,0xffb4dcff);
        status.setGravity(Gravity.CENTER);
        status.setBackgroundColor(0xdd101318);status.setVisibility(View.GONE);
        java.util.function.Consumer<String> fail=msg->{
            if(dialog.isShowing()){
                dialog.dismiss();
                Toast.makeText(this,msg,Toast.LENGTH_LONG).show();
            }
        };
        NeuralRdp client=new NeuralRdp(this,pin,msg->{
            if(!dialog.isShowing())return;
            if(msg.startsWith("Connected"))status.setText("Waiting for the first frame…");
            else if(msg.startsWith("Connecting"))status.setText(msg);
            else fail.accept(msg);
        });
        RelayScreen display=new RelayScreen(this,client,()->fail.accept("Unsupported display size"));
        client.relay=display;
        frame.addView(display,new FrameLayout.LayoutParams(-1,-1));
        frame.addView(scroll,new FrameLayout.LayoutParams(-1,-1));
        frame.addView(status,new FrameLayout.LayoutParams(-1,dp(56),Gravity.CENTER));
        String ticket=java.util.UUID.randomUUID().toString();
        Runnable check=new Runnable(){
            int ticks=0;
            boolean connecting=false;
            public void run(){
                if(!dialog.isShowing())return;
                if(link!=peer||!host.equals(neuralHost())||!pin.equals(peer.currentPin())){fail.accept("Synapse disconnected");return;}
                if(!connecting){
                    if(ticket.equals(peer.relayReply)){
                        peer.relayRequest=null;
                        connecting=true;ticks=0;
                        String secret=pass.getText().toString();pass.setText("");
                        try{client.connect(host,user.getText().toString(),secret);}
                        catch(RuntimeException e){fail.accept("Could not open the RDP session");return;}
                    }else if(++ticks>55){fail.accept("Enable Relay on the laptop, then retry after any transfers finish");return;}
                }else if(display.ready()&&client.isConnected()){
                    if(status.getVisibility()!=View.GONE){
                        status.setVisibility(View.GONE);
                        Toast.makeText(MainActivity.this,(client.relayUsb?"USB":"Wi-Fi")+"   ·   "+display.receivedSize(),Toast.LENGTH_SHORT).show();
                    }
                    handler.postDelayed(this,2000);return;
                }else if(++ticks>100){fail.accept("No display received. Check laptop Desktop Sharing.");return;}
                handler.postDelayed(this,200);
            }
        };
        start.setOnClickListener(v->{
            if(pass.length()==0||user.length()==0){help.setText("Enter your Neural Control login first.");return;}
            start.setEnabled(false);
            prefs.edit().putBoolean("fast",fastMode.isChecked()).apply();
            client.relaySize=fastMode.isChecked()?"1024x640":"1280x720";
            client.relayUsb=wire.isChecked();
            if(fastMode.isChecked()&&!client.relayUsb){
                try{
                    android.net.wifi.WifiManager wifi=getApplicationContext().getSystemService(android.net.wifi.WifiManager.class);
                    if(wifi!=null){
                        boost[0]=wifi.createWifiLock(android.net.wifi.WifiManager.WIFI_MODE_FULL_LOW_LATENCY,"Synapse:Relay");
                        boost[0].setReferenceCounted(false);
                        boost[0].acquire();
                    }
                }catch(RuntimeException ignored){boost[0]=null;}
            }
            ((android.view.inputmethod.InputMethodManager)getSystemService(INPUT_METHOD_SERVICE)).hideSoftInputFromWindow(pass.getWindowToken(),0);
            scroll.setVisibility(View.GONE);status.setVisibility(View.VISIBLE);
            peer.relayRequest=ticket;handler.post(check);
        });
        dialog.setOnDismissListener(d->{
            handler.removeCallbacks(check);
            if(ticket.equals(peer.relayRequest))peer.relayRequest=null;
            try{if(boost[0]!=null&&boost[0].isHeld())boost[0].release();}catch(RuntimeException ignored){}
            pass.setText("");display.end();client.close();relayDialog=null;
            if(!isFinishing()&&!isDestroyed())setRequestedOrientation(previousRotation);
        });
        setRequestedOrientation(android.content.pm.ActivityInfo.SCREEN_ORIENTATION_LOCKED);
        dialog.setContentView(frame);relayDialog=dialog;dialog.show();
        Window w=dialog.getWindow();w.setLayout(-1,-1);
        w.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_HIDDEN);
        WindowInsetsController bar=w.getInsetsController();
        if(bar!=null){
            bar.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
            bar.hide(WindowInsets.Type.systemBars());
        }
    }



    private android.graphics.drawable.GradientDrawable neuralBg(
        int color, int radius, int stroke) {

        android.graphics.drawable.GradientDrawable bg =
            new android.graphics.drawable.GradientDrawable();

        bg.setColor(color);
        bg.setCornerRadius(dp(radius));

        if (stroke != 0)
            bg.setStroke(dp(1), stroke);

        return bg;
    }

    private TextView neuralLabel(String value, int size, int color) {
        TextView t = new TextView(this);
        t.setText(value);
        t.setTextSize(size);
        t.setTextColor(color);
        t.setGravity(Gravity.CENTER_VERTICAL);
        return t;
    }

    private Button neuralButton(String value, boolean primary) {
        Button b = new Button(this);
        b.setText(value);
        b.setAllCaps(false);
        b.setTextSize(14);
        b.setMinHeight(0);
        b.setMinimumHeight(0);
        b.setMinWidth(0);
        b.setMinimumWidth(0);
        b.setPadding(dp(8),0,dp(8),0);

        b.setTextColor(Color.parseColor(
            primary ? "#001522" : "#83CFFF"));

        b.setBackground(neuralBg(
            Color.parseColor(primary ? "#83CFFF" : "#242424"),
            16, 0));

        return b;
    }

    private EmbeddedControl activeNeuralDialog;

    private static final String LOCAL_NETWORK =
        "android.permission.ACCESS_LOCAL_NETWORK";

    private boolean localNetworkAllowed() {
        return Build.VERSION.SDK_INT < 37 ||
            checkSelfPermission(LOCAL_NETWORK) ==
                android.content.pm.PackageManager.PERMISSION_GRANTED;
    }

    private String pairedRdp(){
        String pin=link==null?"":link.currentPin();
        if(pin.isEmpty())Toast.makeText(this,"Waiting for laptop certificate. Enable Desktop Sharing on port 3389 and reconnect Synapse.",Toast.LENGTH_LONG).show();
        return pin;
    }
    private String neuralHost() {
        if (link == null || connection == null ||
            !connection.getText().toString().startsWith("Connected"))
            return null;

        return link.verifiedAddress();
    }

    void openNeuralControl(){

        if (!localNetworkAllowed()) {
            requestPermissions(new String[]{LOCAL_NETWORK}, 913);
            return;
        }

        if (activeNeuralDialog != null &&
            activeNeuralDialog.isShowing()) return;

        if (neuralHost() == null) {
            new android.app.AlertDialog.Builder(this)
                .setTitle("Connect your laptop first")
                .setMessage("Neural Control uses your verified Synapse connection.")
                .setPositiveButton("OK", null)
                .show();
            return;
        }

        final String pin=pairedRdp();
        if(pin.isEmpty())return;
        final Link pairedPeer=link;
        final SharedPreferences controlPrefs =
            getSharedPreferences("neural_control", MODE_PRIVATE);


        final int blue = Color.parseColor("#83CFFF");
        final int muted = Color.parseColor("#999999");
        final int surface = Color.parseColor("#151515");

        EmbeddedControl dialog = new EmbeddedControl();



        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(1);
        layout.setPadding(dp(18),dp(16),dp(18),dp(16));
        layout.setBackgroundColor(Color.BLACK);

        LinearLayout header = new LinearLayout(this);
        header.setGravity(Gravity.CENTER_VERTICAL);

        TextView title = neuralLabel("Neural Control",24,Color.WHITE);
        title.setTypeface(null,Typeface.BOLD);

        header.addView(title,
            new LinearLayout.LayoutParams(0,dp(48),1));

        Button exit = neuralButton("Close",false);
        exit.setOnClickListener(v -> dialog.dismiss());

        header.addView(exit,
            new LinearLayout.LayoutParams(dp(76),dp(40)));

        layout.addView(header);

        TextView status = neuralLabel("Disconnected",13,muted);
        layout.addView(status,
            new LinearLayout.LayoutParams(-1,dp(32)));

        android.widget.FrameLayout content =
            new android.widget.FrameLayout(this);

        layout.addView(content,
            new LinearLayout.LayoutParams(-1,0,1));

        // LOGIN SCREEN

        ScrollView loginScroll = new ScrollView(this);
        loginScroll.setFillViewport(true);

        LinearLayout login = new LinearLayout(this);
        login.setOrientation(1);
        login.setGravity(Gravity.CENTER_VERTICAL);

        loginScroll.addView(login);
        content.addView(loginScroll,
            new android.widget.FrameLayout.LayoutParams(-1,-1));

        TextView loginTitle =
            neuralLabel("Connect to your laptop",23,Color.WHITE);

        loginTitle.setTypeface(null,Typeface.BOLD);
        login.addView(loginTitle);

        TextView subtitle =
            neuralLabel("Secure remote control",14,muted);

        login.addView(subtitle,
            new LinearLayout.LayoutParams(-1,dp(48)));

        LinearLayout fields = new LinearLayout(this);
        fields.setOrientation(1);
        fields.setPadding(dp(16),dp(10),dp(16),dp(10));
        fields.setBackground(neuralBg(surface,22,
            Color.parseColor("#292929")));

        EditText username = new EditText(this);
        username.setHint("RDP username");
        username.setSingleLine(true);
        username.setSaveEnabled(false);
        username.setTextColor(Color.WHITE);
        username.setHintTextColor(muted);
        username.setBackgroundColor(Color.TRANSPARENT);

        fields.addView(username,
            new LinearLayout.LayoutParams(-1,dp(56)));

        View separator = new View(this);
        separator.setBackgroundColor(Color.parseColor("#303030"));

        fields.addView(separator,
            new LinearLayout.LayoutParams(-1,dp(1)));

        EditText password = new EditText(this);
        password.setHint("RDP password");
        password.setSingleLine(true);
        password.setInputType(129);
        password.setSaveEnabled(false);
        password.setTextColor(Color.WHITE);
        password.setHintTextColor(muted);
        password.setBackgroundColor(Color.TRANSPARENT);

        fields.addView(password,
            new LinearLayout.LayoutParams(-1,dp(56)));

        login.addView(fields);

        CheckBox remember = new CheckBox(this);
        remember.setText("Remember credentials");
        remember.setTextColor(Color.WHITE);
        remember.setButtonTintList(
            android.content.res.ColorStateList.valueOf(blue));

        login.addView(remember);

        CheckBox auto = new CheckBox(this);
        auto.setText("Auto-connect");
        auto.setTextColor(Color.WHITE);
        auto.setEnabled(false);
        auto.setButtonTintList(
            android.content.res.ColorStateList.valueOf(blue));

        login.addView(auto);

        remember.setOnCheckedChangeListener((b,checked) -> {
            auto.setEnabled(checked);
            if (!checked) auto.setChecked(false);
        });

        NeuralCredentials credentials =
            new NeuralCredentials(this,fingerprint+pin);

        try {
            org.json.JSONObject saved = credentials.load();

            if (saved != null) {
                username.setText(saved.optString("username"));
                password.setText(saved.optString("password"));
                remember.setChecked(true);
                auto.setChecked(saved.optBoolean("auto"));
            }
        } catch (Exception e) {
            status.setText("Saved login unavailable");
        }

        Button connect = neuralButton("Connect",true);

        LinearLayout.LayoutParams connectParams =
            new LinearLayout.LayoutParams(-1,dp(56));

        connectParams.topMargin = dp(18);
        login.addView(connect,connectParams);

        // Small destructive action, BELOW Connect.

        TextView forget = neuralLabel(
            "Forget saved credentials",12,
            Color.parseColor("#A78989"));

        forget.setGravity(Gravity.CENTER);
        forget.setClickable(true);
        forget.setFocusable(true);

        login.addView(forget,
            new LinearLayout.LayoutParams(-1,dp(48)));

        forget.setOnClickListener(v -> {
            new android.app.AlertDialog.Builder(this)
                .setTitle("Forget credentials?")
                .setMessage(
                    "You will need to enter your RDP login again.")
                .setNegativeButton("Cancel",null)
                .setPositiveButton("Forget",(d,w) -> {
                    try {
                        credentials.forget();
                        username.setText("");
                        password.setText("");
                        remember.setChecked(false);
                        auto.setChecked(false);
                        status.setText("Saved credentials removed");
                    } catch (Exception e) {
                        status.setText("Unable to clear credentials");
                    }
                })
                .show();
        });

        // CONNECTED SCREEN

        LinearLayout controls = new LinearLayout(this);
        controls.setOrientation(1);
        controls.setVisibility(View.GONE);

        content.addView(controls,
            new android.widget.FrameLayout.LayoutParams(-1,-1));

        final String[] pending = new String[2];
        final boolean[] sessionReady = {false};

        NeuralRdp rdp = new NeuralRdp(this,pin,message -> {

            if (!dialog.isShowing()) return;

            status.setText(message);

            if (message.startsWith("Connected")) {

                status.setTextColor(Color.parseColor("#72D6AC"));
                status.setText("Connected");
                sessionReady[0] = true;

                try {
                    if (remember.isChecked() &&
                        pending[0] != null && pending[1] != null) {

                        credentials.save(
                            pending[0],pending[1],auto.isChecked());

                    } else if (!remember.isChecked()) {
                        credentials.forget();
                    }
                } catch (Exception e) {
                    status.setText("Connected — login not saved");
                }

                pending[0] = pending[1] = null;

                loginScroll.setVisibility(View.GONE);
                controls.setVisibility(View.VISIBLE);
            }

            if (message.equals("Disconnected") ||
                message.equals("RDP connection failed") ||
                message.equals("Native session creation failed") ||
                message.equals("Invalid RDP configuration") ||
                message.equals("Unable to start RDP connection") ||
                message.startsWith("Previous session") ||
                message.equals("Laptop address unavailable")) {

                if (!sessionReady[0] && pending[1] != null)
                    password.setText(pending[1]);

                pending[0] = pending[1] = null;
                sessionReady[0] = false;

                status.setTextColor(muted);

                controls.setVisibility(View.GONE);
                loginScroll.setVisibility(View.VISIBLE);

                connect.setEnabled(true);
                connect.setText("Reconnect");
                forget.setEnabled(true);
                remember.setEnabled(true);
                auto.setEnabled(remember.isChecked());

                android.view.inputmethod.InputMethodManager ime =
                    (android.view.inputmethod.InputMethodManager)
                    getSystemService(INPUT_METHOD_SERVICE);

                ime.hideSoftInputFromWindow(
                    layout.getWindowToken(), 0);

                if (remember.isChecked() && password.length() == 0) {
                    try {
                        org.json.JSONObject saved = credentials.load();
                        if (saved != null)
                            password.setText(saved.optString("password"));
                    } catch (Exception ignored) {}
                }
            }
        });

        NeuralTouchpad pad = new NeuralTouchpad(this);
        pad.setRdp(rdp);
        pad.configure(
            controlPrefs.getFloat("sensitivity", 1.0f),
            controlPrefs.getBoolean("natural_scroll", true));


        pad.setBackground(neuralBg(surface,24,
            Color.parseColor("#292929")));

        pad.setClipToOutline(true);

        LinearLayout.LayoutParams padParams =
            new LinearLayout.LayoutParams(-1,0,1);

        padParams.topMargin = dp(8);
        padParams.bottomMargin = dp(10);

        controls.addView(pad,padParams);

        // Physical mouse buttons

        LinearLayout clicks = new LinearLayout(this);

        Button left = neuralButton("Left click",false);
        Button right = neuralButton("Right click",false);

        left.setOnClickListener(v -> rdp.click());
        right.setOnClickListener(v -> rdp.rightClick());

        LinearLayout.LayoutParams leftParams =
            new LinearLayout.LayoutParams(0,dp(52),1);

        leftParams.rightMargin = dp(5);

        clicks.addView(left,leftParams);

        LinearLayout.LayoutParams rightParams =
            new LinearLayout.LayoutParams(0,dp(52),1);

        rightParams.leftMargin = dp(5);

        clicks.addView(right,rightParams);

        controls.addView(clicks);

        // Hidden keyboard input target

        NeuralKeyboard remoteText = new NeuralKeyboard(this);
        remoteText.setRdp(rdp);
        remoteText.setAlpha(0f);
        remoteText.setImportantForAccessibility(
            View.IMPORTANT_FOR_ACCESSIBILITY_NO);

        controls.addView(remoteText,
            new LinearLayout.LayoutParams(1,1));

        // Collapsible shortcut tray

        LinearLayout shortcuts = new LinearLayout(this);
        shortcuts.setOrientation(1);
        shortcuts.setVisibility(View.GONE);

        String[][] labels = {
            {"Esc","Tab","Enter"},
            {"Left","Up","Down","Right"},
            {"Ctrl+C","Ctrl+V","Ctrl+Z","Alt+Tab"}
        };

        int[][] codes = {
            {0x1B,0x09,0x0D},
            {0x25,0x26,0x28,0x27},
            {0x43,0x56,0x5A,0x09}
        };

        for (int i=0;i<labels.length;i++) {

            LinearLayout row = new LinearLayout(this);

            for (int j=0;j<labels[i].length;j++) {

                final int group = i;
                final int index = j;

                Button b = neuralButton(labels[i][j],false);
                b.setTextSize(12);

                b.setOnClickListener(v -> {
                    if (group == 2)
                        rdp.shortcut(
                            index == 3 ? 0x12 : 0x11,
                            codes[group][index]);
                    else
                        rdp.key(codes[group][index]);
                });

                LinearLayout.LayoutParams params =
                    new LinearLayout.LayoutParams(0,dp(42),1);

                params.setMargins(dp(3),dp(3),dp(3),dp(3));

                row.addView(b,params);
            }

            shortcuts.addView(row);
        }

        controls.addView(shortcuts);

        // Bottom toolbar

        LinearLayout toolbar = new LinearLayout(this);

        Button keyboardButton = neuralButton("Keyboard",false);
        Button keysButton = neuralButton("Shortcuts",false);
        Button settingsButton = neuralButton("Settings",false);

        keyboardButton.setOnClickListener(v -> {

            android.view.inputmethod.InputMethodManager ime =
                (android.view.inputmethod.InputMethodManager)
                getSystemService(INPUT_METHOD_SERVICE);

            remoteText.requestFocus();

            remoteText.post(() -> ime.showSoftInput(
                remoteText,
                android.view.inputmethod.InputMethodManager.SHOW_IMPLICIT));
        });

        keysButton.setOnClickListener(v -> {
            shortcuts.setVisibility(
                shortcuts.getVisibility() == View.VISIBLE
                    ? View.GONE : View.VISIBLE);
        });

        settingsButton.setOnClickListener(v -> {
            new android.app.AlertDialog.Builder(this)
                .setTitle("Neural Control")
                .setItems(new String[]{
                    "Disconnect",
                    "Touchpad preferences",
                    "Forget saved credentials"
                },(d,which) -> {
                    if (which == 0) {
                        dialog.dismiss();
                    } else if (which == 1) {

                        LinearLayout options =
                            new LinearLayout(this);
                        options.setOrientation(1);
                        options.setPadding(
                            dp(24), dp(16), dp(24), dp(12));

                        float speed = controlPrefs.getFloat(
                            "sensitivity", 1.0f);

                        TextView value = neuralLabel(
                            String.format(java.util.Locale.ROOT,
                                "Pointer sensitivity: %.1fx", speed),
                            15, Color.WHITE);

                        options.addView(value);

                        SeekBar sensitivity = new ObsidianSlider(this);
                        sensitivity.setMax(20);
                        sensitivity.setProgress(
                            Math.round((speed - 0.5f) * 10));

                        options.addView(sensitivity,new LinearLayout.LayoutParams(-1,dp(52)));

                        sensitivity.setOnSeekBarChangeListener(
                            new SeekBar.OnSeekBarChangeListener() {
                                public void onStartTrackingTouch(SeekBar b) {}
                                public void onStopTrackingTouch(SeekBar b) {}

                                public void onProgressChanged(
                                    SeekBar b, int p, boolean user) {

                                    value.setText(String.format(
                                        java.util.Locale.ROOT,
                                        "Pointer sensitivity: %.1fx",
                                        0.5f + p / 10f));
                                }
                            });

                        Switch natural = new WorkspaceSwitch(this);
                        natural.setText("Natural scrolling");
                        natural.setTextColor(Color.WHITE);
                        natural.setChecked(controlPrefs.getBoolean(
                            "natural_scroll", true));

                        options.addView(natural);

                        new android.app.AlertDialog.Builder(this)
                            .setTitle("Touchpad preferences")
                            .setView(options)
                            .setNegativeButton("Cancel", null)
                            .setPositiveButton("Save", (a,b) -> {
                                float selected =
                                    0.5f + sensitivity.getProgress()/10f;

                                controlPrefs.edit()
                                    .putFloat("sensitivity", selected)
                                    .putBoolean("natural_scroll",
                                        natural.isChecked())
                                    .apply();

                                pad.configure(
                                    selected, natural.isChecked());
                            })
                            .show();

                    } else {
                        new android.app.AlertDialog.Builder(this)
                            .setTitle("Forget credentials?")
                            .setMessage(
                                "Your current session will remain connected.")
                            .setNegativeButton("Cancel",null)
                            .setPositiveButton("Forget",(a,b) -> {
                                try {
                                    credentials.forget();
                                    remember.setChecked(false);
                                    auto.setChecked(false);
                                } catch (Exception e) {
                                    status.setText(
                                        "Unable to clear credentials");
                                }
                            })
                            .show();
                    }
                })
                .show();
        });

        for (Button b : new Button[]{
            keyboardButton,keysButton,settingsButton}) {

            LinearLayout.LayoutParams params =
                new LinearLayout.LayoutParams(0,dp(48),1);

            params.setMargins(dp(3),dp(10),dp(3),0);
            toolbar.addView(b,params);
        }

        controls.addView(toolbar);

        connect.setOnClickListener(v -> {

            if (username.length() == 0 ||
                password.length() == 0) {

                status.setText("Enter your RDP credentials");
                return;
            }

            String host = neuralHost();

            if (host == null || pairedPeer!=link || !pin.equals(pairedPeer.currentPin())) {
                status.setText("Reconnect your laptop first");
                return;
            }

            pending[0] = username.getText().toString();
            pending[1] = password.getText().toString();

            password.setText("");

            connect.setEnabled(false);
            connect.setText("Connecting...");
            forget.setEnabled(false);
            remember.setEnabled(false);
            auto.setEnabled(false);

            android.view.inputmethod.InputMethodManager ime =
                (android.view.inputmethod.InputMethodManager)
                getSystemService(INPUT_METHOD_SERVICE);

            ime.hideSoftInputFromWindow(
                password.getWindowToken(),0);

            rdp.connect(host,pending[0],pending[1]);
        });

        dialog.setOnDismissListener(d -> {
            activeNeuralDialog = null;
            pending[0] = pending[1] = null;
            password.setText("");
            rdp.close();
        });

        dialog.setContentView(layout);
        activeNeuralDialog = dialog;
        dialog.show();

        if (remember.isChecked() && auto.isChecked())
            connect.post(() -> {
                if (dialog.isShowing()) connect.performClick();
            });
    }




    java.util.function.IntConsumer swipePage;
    float swipeX,swipeY; boolean swipeAllowed;
    @Override public boolean dispatchTouchEvent(android.view.MotionEvent e){
        if(e.getActionMasked()==MotionEvent.ACTION_DOWN){swipeX=e.getRawX();swipeY=e.getRawY();swipeAllowed=!overSlider(getWindow().getDecorView(),swipeX,swipeY);}
        if(e.getPointerCount()>1)swipeAllowed=false;
        if(e.getActionMasked()==MotionEvent.ACTION_UP && swipeAllowed && swipePage!=null){float dx=e.getRawX()-swipeX,dy=e.getRawY()-swipeY;if(Math.abs(dx)>dp(100)&&Math.abs(dx)>2*Math.abs(dy)){MotionEvent cancel=MotionEvent.obtain(e);cancel.setAction(MotionEvent.ACTION_CANCEL);super.dispatchTouchEvent(cancel);cancel.recycle();swipePage.accept(dx<0?1:-1);return true;}}
        return super.dispatchTouchEvent(e);
    }
    boolean overSlider(View v,float x,float y){if(!v.isShown())return false; if(v instanceof SeekBar || v instanceof EditText || v instanceof Switch || v instanceof NeuralTouchpad){int[] loc=new int[2];v.getLocationOnScreen(loc);return x>=loc[0]&&x<=loc[0]+v.getWidth()&&y>=loc[1]&&y<=loc[1]+v.getHeight();}if(v instanceof ViewGroup){ViewGroup g=(ViewGroup)v;for(int i=0;i<g.getChildCount();i++)if(overSlider(g.getChildAt(i),x,y))return true;}return false;}
    ImageView mediaArt; String lastArt="";
    TextView mediaTitle,mediaArtist,mediaTime;
    Button mediaPlay,mediaNext,mediaPrevious;
    SeekBar mediaSeek;
    org.json.JSONObject mediaState;
    volatile org.json.JSONObject pendingMedia;
    boolean draggingMedia=false;

    void mediaAction(String action,long offset){
        if(link==null || mediaState==null ||
           !mediaState.optBoolean("available") ||
           !connection.getText().toString().startsWith("Connected"))
            return;

        try{
            pendingMedia=new org.json.JSONObject()
                .put("player",mediaState.optString("player"))
                .put("action",action)
                .put("offset",offset);
        }catch(Exception ignored){}
    }

    String mediaClock(long millis){
        long seconds=Math.max(0,millis)/1000;
        return String.format(java.util.Locale.ROOT,
            "%d:%02d",seconds/60,seconds%60);
    }

    void updateMedia(org.json.JSONObject state){
        mediaState=state;
        if(mediaTitle==null)return;

        boolean available=state!=null &&
            state.optBoolean("available");

        String art=available?state.optString("art", ""):"";
        if(mediaArt!=null&&!art.equals(lastArt)){lastArt=art;mediaArt.setImageDrawable(new WorkspaceArt());try{if(art.length()>0&&art.length()<=24000){byte[] data=android.util.Base64.decode(art,android.util.Base64.DEFAULT);android.graphics.BitmapFactory.Options o=new android.graphics.BitmapFactory.Options();o.inJustDecodeBounds=true;android.graphics.BitmapFactory.decodeByteArray(data,0,data.length,o);if(o.outWidth>0&&o.outHeight>0&&o.outWidth<=256&&o.outHeight<=256){o.inJustDecodeBounds=false;mediaArt.setImageBitmap(android.graphics.BitmapFactory.decodeByteArray(data,0,data.length,o));}}}catch(Exception ignored){}}
        if(!available){
            mediaTitle.setText("No available laptop player");
            mediaArtist.setText("Enable media controls in the laptop tray");
            mediaTime.setText("—");
            mediaPlay.setEnabled(false);
            mediaNext.setEnabled(false);
            mediaPrevious.setEnabled(false);
            mediaSeek.setEnabled(false);
            mediaSeek.setProgress(0);
            return;
        }

        String title=state.optString("title","");
        mediaTitle.setText(title.isEmpty()?"Unknown track":title);
        mediaArtist.setText(state.optString("artist",""));

        boolean playing=state.optBoolean("playing");

        mediaPlay.setText(playing?"Ⅱ":"▶");mediaPlay.setContentDescription(playing?"Pause":"Play");
        mediaPlay.setEnabled(
            state.optBoolean(playing?"pause":"play"));
        mediaNext.setEnabled(state.optBoolean("next"));
        mediaPrevious.setEnabled(state.optBoolean("previous"));

        long duration=state.optLong("duration",0);
        long position=state.optLong("position",0);

        mediaTime.setText(
            mediaClock(position)+" / "+mediaClock(duration));

        mediaSeek.setEnabled(
            state.optBoolean("seek") && duration>0);

        if(!draggingMedia){
            mediaSeek.setProgress(duration>0?
                (int)Math.max(0,Math.min(1000,
                    position*1000.0/duration)):0);
        }
    }

    TextView notificationStatus;
    Switch notificationToggle;

    void refreshNotificationStatus(){
        if(notificationStatus==null)return;

        boolean granted=NeuralNotifications.permitted(this);

        int selected=NeuralNotifications.prefs(this)
            .getStringSet("apps",java.util.Collections.emptySet()).size();

        notificationStatus.setText(
            (granted?"Notification access granted":
                     "Notification access required")+
            " • "+selected+" selected apps");
    }

    void chooseNotificationApps(){
        android.content.pm.PackageManager pm=getPackageManager();

        Intent query=new Intent(Intent.ACTION_MAIN);
        query.addCategory(Intent.CATEGORY_LAUNCHER);

        java.util.TreeMap<String,String> apps=
            new java.util.TreeMap<>(String.CASE_INSENSITIVE_ORDER);

        for(android.content.pm.ResolveInfo info:
                pm.queryIntentActivities(query,0)){

            String pkg=info.activityInfo.packageName;

            if(!NeuralNotifications.allowedPackage(this,pkg))
                continue;

            String label=info.loadLabel(pm).toString();

            apps.put(label+" ("+pkg+")",pkg);
        }

        String[] labels=apps.keySet().toArray(new String[0]);
        String[] packages=apps.values().toArray(new String[0]);

        java.util.Set<String> chosen=new java.util.HashSet<>(
            NeuralNotifications.prefs(this).getStringSet(
                "apps",java.util.Collections.emptySet()));

        boolean[] checked=new boolean[packages.length];

        for(int i=0;i<packages.length;i++)
            checked[i]=chosen.contains(packages[i]);

        new android.app.AlertDialog.Builder(this)
            .setTitle("Apps allowed to send arrival alerts")
            .setMultiChoiceItems(labels,checked,(dialog,index,value)->{
                if(value)chosen.add(packages[index]);
                else chosen.remove(packages[index]);
            })
            .setPositiveButton("Save",(dialog,which)->{
                NeuralNotifications.clear();
                NeuralNotifications.prefs(this).edit()
                    .putStringSet("apps",chosen).apply();
                refreshNotificationStatus();
            })
            .setNegativeButton("Cancel",null)
            .show();
    }

    @Override protected void onResume(){
        super.onResume();
        refreshNotificationStatus();
    }

    volatile String outgoingClipboard;
    String incomingClipboard;
    TextView clipboardStatus;

    android.content.ClipboardManager clipboardManager(){
        return (android.content.ClipboardManager)
            getSystemService(CLIPBOARD_SERVICE);
    }

    void sendClipboard(){
        if(link==null || !connection.getText().toString()
                .startsWith("Connected")){
            clipboardStatus.setText("Connect your laptop first");
            return;
        }

        android.content.ClipData data=clipboardManager().getPrimaryClip();

        if(data==null || data.getItemCount()==0){
            clipboardStatus.setText("Clipboard is empty");
            return;
        }

        CharSequence value=data.getItemAt(0).getText();

        if(value==null){
            clipboardStatus.setText("Only text is supported");
            return;
        }

        String text=value.toString();

        if(text.isEmpty() || text.getBytes(
                java.nio.charset.StandardCharsets.UTF_8).length>65536){
            clipboardStatus.setText("Text must be between 1 byte and 64 KiB");
            return;
        }

        final int session=generation;

        new android.app.AlertDialog.Builder(this)
            .setTitle("Send clipboard?")
            .setMessage("Share copied text with your paired laptop?")
            .setPositiveButton("Send",(d,w)->{
                if(generation!=session || link==null)return;
                outgoingClipboard=text;
                clipboardStatus.setText("Clipboard queued");
            })
            .setNegativeButton("Cancel",null)
            .show();
    }

    void copyIncomingClipboard(){
        if(incomingClipboard==null){
            clipboardStatus.setText("No incoming text");
            return;
        }

        final String selected=incomingClipboard;

        new android.app.AlertDialog.Builder(this)
            .setTitle("Replace clipboard?")
            .setMessage("Copy received text to this phone?")
            .setPositiveButton("Copy",(d,w)->{
                if(incomingClipboard!=selected)return;

                android.content.ClipData data=
                    android.content.ClipData.newPlainText(
                        "Synapse",selected);

                android.os.PersistableBundle extras=
                    new android.os.PersistableBundle();

                extras.putBoolean(
                    "android.content.extra.IS_SENSITIVE",true);

                data.getDescription().setExtras(extras);
                clipboardManager().setPrimaryClip(data);

                incomingClipboard=null;
                clipboardStatus.setText("Copied to phone");
            })
            .setNegativeButton("Cancel",null)
            .show();
    }

    void clearClipboardExchange(){
        outgoingClipboard=null;
        incomingClipboard=null;

        if(clipboardStatus!=null)
            clipboardStatus.setText("No incoming text");
    }


 synchronized void saveRetry(java.io.File file,boolean failed){
    java.util.Set<String> entries=new java.util.HashSet<>(
        getPreferences(0).getStringSet("retry_files",
            java.util.Collections.emptySet()));
    if(failed)entries.add(file.getAbsolutePath());
    else entries.remove(file.getAbsolutePath());
    getPreferences(0).edit().putStringSet("retry_files",entries).commit();
 }

 synchronized java.util.ArrayList<String> retryEntries(){
    return new java.util.ArrayList<>(
        getPreferences(0).getStringSet("retry_files",
            java.util.Collections.emptySet()));
 }

 void showRetryHistory(){
    new android.app.AlertDialog.Builder(this)
        .setTitle("Transfer history")
        .setMessage(getPreferences(0).getString("history","No transfers yet"))
        .setPositiveButton("Close",null)
        .setNeutralButton("Retry failed",(dialog,which)->showRetryFiles())
        .show();
 }

 void showRetryFiles(){
    java.util.ArrayList<String> entries=retryEntries();
    if(entries.isEmpty()){
        new android.app.AlertDialog.Builder(this)
            .setTitle("Retry transfers")
            .setMessage("No failed outgoing transfers.")
            .setPositiveButton("Close",null).show();
        return;
    }

    String[] labels=new String[entries.size()];
    for(int i=0;i<entries.size();i++){
        java.io.File f=new java.io.File(entries.get(i));
        labels[i]=f.getName()+" ("+f.length()+" bytes)";
    }

    new android.app.AlertDialog.Builder(this)
        .setTitle("Choose a file to retry")
        .setItems(labels,(dialog,index)->{
            java.io.File f=new java.io.File(entries.get(index));
            if(link==null){
                transfer.setText("Connect first");
                return;
            }
            if(!f.isFile()){
                saveRetry(f,false);
                transfer.setText("Retry failed: source file unavailable");
                return;
            }
            if(!retryEntries().contains(f.getAbsolutePath()))return;
            if(files.contains(f))return;
            files.add(f);
            transfer.setText("Retry queued: "+f.getName());
        })
        .setNegativeButton("Close",null)
        .show();
 }

 final java.util.concurrent.ConcurrentLinkedQueue<java.io.File> files=new java.util.concurrent.ConcurrentLinkedQueue<>(); TextView transfer; NeuralDiagram neural; Link link; android.net.nsd.NsdManager nsd; android.net.nsd.NsdManager.DiscoveryListener discovery; volatile String discoveredIp; volatile String fingerprint=""; volatile boolean resolving; volatile int generation; TextView connection; EditText pairing; volatile String telemetry="{\"battery\":-1,\"charging\":false}"; LinearLayout root; TextView battery; final Handler handler=new Handler(Looper.getMainLooper());
 int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
 GradientDrawable bg(String a,String b,int r){GradientDrawable d=new GradientDrawable();d.setColor(Color.parseColor(a));d.setCornerRadius(dp(r));if(r>0)d.setStroke(dp(1),Color.parseColor("#292929"));return d;}
 TextView text(String s,int size,String color){TextView t=new TextView(this);t.setText(s);t.setTextSize(size);t.setTextColor(Color.parseColor(color));t.setTypeface(Typeface.create(size>=20?"sans-serif-condensed":"sans-serif",size>=20?Typeface.BOLD:Typeface.NORMAL));return t;}
 LinearLayout card(String title,String desc){LinearLayout c=new LinearLayout(this);c.setOrientation(1);c.setPadding(dp(20),dp(18),dp(20),dp(18));c.setBackground(bg("#151515","#151515",24));LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);p.bottomMargin=dp(12);root.addView(c,p);TextView h=text(title,12,"#83CFFF");h.setTypeface(null,Typeface.BOLD);h.setLetterSpacing(.12f);c.addView(h);TextView d=text(desc,14,"#AAAAAA");d.setPadding(0,dp(7),0,0);c.addView(d);return c;}
 Button motionButton(){return new MotionButton();}
 final class MotionButton extends Button {
    MotionButton(){
        super(MainActivity.this);
        setAllCaps(false); setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL)); setTextColor(Color.parseColor("#F5F5F5"));
        setBackgroundTintList(null); setStateListAnimator(null);
        setMinHeight(dp(48)); setPadding(dp(16),dp(12),dp(16),dp(12));
        android.graphics.drawable.StateListDrawable states=new android.graphics.drawable.StateListDrawable();
        states.addState(new int[]{-android.R.attr.state_enabled},bg("#191919","#191919",20));
        states.addState(new int[]{android.R.attr.state_pressed},bg("#353535","#303030",20));
        states.addState(new int[]{android.R.attr.state_focused},bg("#353535","#151515",20));
        states.addState(new int[]{},bg("#282828","#151515",20));
        setBackground(states);setTextSize(14);
    }
    @Override public void setPressed(boolean pressed){
        boolean changed=pressed!=isPressed(); super.setPressed(pressed);
        if(!changed)return;
        animate().cancel();
        if(pressed&&isEnabled()){
            performHapticFeedback(HapticFeedbackConstants.CLOCK_TICK);
            animate().scaleX(.96f).scaleY(.96f).setDuration(80).setInterpolator(new android.view.animation.DecelerateInterpolator()).start();
        }else{
            animate().scaleX(1f).scaleY(1f).setDuration(220).setInterpolator(new android.view.animation.OvershootInterpolator(1.2f)).start();
        }
    }
    @Override protected void onDetachedFromWindow(){animate().cancel();setScaleX(1f);setScaleY(1f);super.onDetachedFromWindow();}
 }
 void navStyle(Button b){android.graphics.drawable.StateListDrawable d=new android.graphics.drawable.StateListDrawable();d.addState(new int[]{android.R.attr.state_pressed},bg("#353535","#303030",22));d.addState(new int[]{android.R.attr.state_selected},bg("#385568","#385568",22));d.addState(new int[]{},bg("#181818","#181818",22));b.setBackground(d);}
 final class NeuralDiagram extends View {
  final android.graphics.Paint paint=new android.graphics.Paint(3); boolean active=true,online=false; int direction=0; long lastTransfer=0;
  NeuralDiagram(){super(MainActivity.this);setContentDescription("Phone and laptop connection diagram");}
  void connectionState(String s){online=s.startsWith("Connected");if(!online)direction=0;invalidate();}
  void transferState(String s){direction=s.startsWith("Sending:")?1:s.startsWith("Receiving:")?-1:0;lastTransfer=SystemClock.uptimeMillis();invalidate();}
  void color(String s,boolean stroke,float width){paint.setColor(Color.parseColor(s));paint.setStyle(stroke?android.graphics.Paint.Style.STROKE:android.graphics.Paint.Style.FILL);paint.setStrokeWidth(width);paint.setStrokeCap(android.graphics.Paint.Cap.ROUND);}
  void rect(android.graphics.Canvas c,float x,float y,float r,float b,float radius){c.drawRoundRect(x,y,r,b,radius,radius,paint);}
  @Override protected void onDraw(android.graphics.Canvas c){super.onDraw(c);float scale=Math.min(getWidth()/320f,getHeight()/135f);c.save();c.translate((getWidth()-320*scale)/2,(getHeight()-135*scale)/2);c.scale(scale,scale);
   String ink=online?"#83CFFF":"#777777";color("#181818",false,1);rect(c,30,9,73,93,9);rect(c,231,23,306,75,4);color(ink,true,1.7f);rect(c,30,9,73,93,9);rect(c,231,23,306,75,4);c.drawLine(224,80,313,80,paint);c.drawLine(231,85,306,85,paint);color("#222222",false,1);rect(c,34,15,69,87,5);rect(c,235,27,302,71,2);color("#080808",false,1);c.drawCircle(51.5f,19,2,paint);color(ink,false,1);rect(c,44,83,59,85,1);
   color("#343434",true,1.5f);c.drawLine(81,51,222,51,paint);color("#222222",false,1);c.drawCircle(160,51,20,paint);color(ink,true,1.6f);c.drawCircle(160,51,20,paint);c.drawLine(150,46,170,46,paint);c.drawLine(170,46,165,41,paint);c.drawLine(170,56,150,56,paint);c.drawLine(150,56,155,61,paint);
   long now=SystemClock.uptimeMillis();int dir=now-lastTransfer<3000?direction:0;if(online){for(int i=0;i<6;i++){float phase=((now%(dir==0?2400:1100))/(dir==0?2400f:1100f)+i/6f)%1f;float x=dir==0?88+i*25:88+(dir>0?phase:1-phase)*128;if(Math.abs(x-160)<24)continue;color("#83CFFF",false,1);paint.setAlpha(dir==0?(int)(75+180*(.5+.5*Math.sin(phase*6.283))):230);c.drawCircle(x,51,dir==0?2.5f:3f,paint);}}
   color("#EEEEEE",false,1);paint.setTextAlign(android.graphics.Paint.Align.CENTER);paint.setTextSize(11);c.drawText("This phone",52,110,paint);c.drawText("Laptop",268,110,paint);color("#999999",false,1);paint.setTextSize(9);c.drawText(online?"Secure link":"Offline",160,126,paint);c.restore();if(active&&online&&isShown()&&getWindowVisibility()==VISIBLE)postInvalidateDelayed(33);
  }
 }
 void addButton(LinearLayout parent,Button button){LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);p.topMargin=dp(10);parent.addView(button,p);}
 LinearLayout page(String name){LinearLayout p=new LinearLayout(this);p.setOrientation(1);p.setPadding(dp(18),dp(12),dp(18),dp(20));return p;}
 @Override public void onCreate(Bundle b){
 super.onCreate(b);
    setupNotifications();
 getWindow().setStatusBarColor(Color.TRANSPARENT);getWindow().setNavigationBarColor(Color.TRANSPARENT);
 LinearLayout shell=new LinearLayout(this);shell.setOrientation(1);shell.setBackground(bg("#000000","#000000",0));
 shell.setOnApplyWindowInsetsListener((v,insets)->{android.graphics.Insets i=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout());v.setPadding(i.left,i.top,i.right,i.bottom);return insets;});
 setContentView(shell);shell.requestApplyInsets();
 LinearLayout header=new LinearLayout(this);header.setGravity(Gravity.CENTER_VERTICAL);header.setPadding(dp(18),dp(10),dp(18),dp(12));
 ImageView logo=new ImageView(this);logo.setImageResource(R.mipmap.ic_launcher);logo.setBackground(bg("#151515","#151515",12));logo.setClipToOutline(true);header.addView(logo,new LinearLayout.LayoutParams(dp(42),dp(42)));LinearLayout brand=new LinearLayout(this);brand.setOrientation(1);brand.setPadding(dp(12),0,0,0);TextView title=text("S Y N A P S E",21,"#F5F5F5");title.setTypeface(null,Typeface.BOLD);brand.addView(title);brand.addView(text("Personal device ecosystem",12,"#AAAAAA"));header.addView(brand,new LinearLayout.LayoutParams(0,-2,1));Button gear=motionButton();gear.setText("⚙");gear.setContentDescription("Settings");header.addView(gear,new LinearLayout.LayoutParams(dp(48),dp(48)));shell.addView(header);
 ScrollView scroll=new ScrollView(this);scroll.setFillViewport(true);shell.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
 LinearLayout home=page("Home"), settings=page("Settings"), drop=page("Drop"), clips=page("Clip"), alerts=page("Alerts"), player=page("Media"), remote=page("Control");root=home;
 LinearLayout hero=card("YOUR ECOSYSTEM","Your devices. One workspace.");TextView headline=text("Seamlessly connected.",26,"#F5F5F5");headline.setTypeface(null,Typeface.BOLD);hero.addView(headline);neural=new NeuralDiagram();hero.addView(neural,new LinearLayout.LayoutParams(-1,dp(138)));connection=text("Disconnected",14,"#83CFFF");hero.addView(connection);relayButton(hero);
 LinearLayout local=card("THIS DEVICE","A069".equalsIgnoreCase(Build.MODEL)?"Nothing Phone (4a)":Build.MODEL);battery=text("Battery —",30,"#83CFFF");local.addView(battery);
 root=drop;LinearLayout quick=card("QUICKDROP","Share anything. Without the cloud.");Button send=motionButton();send.setText("Send files  →");addButton(quick,send);send.setText("↑\nSelect files");send.setTextSize(22);send.setMinHeight(dp(156));send.setBackground(neuralBg(0xff192832,24,0xff35566b));send.setOnClickListener(v->{Intent pick=new Intent(Intent.ACTION_OPEN_DOCUMENT);pick.setType("*/*");pick.addCategory(Intent.CATEGORY_OPENABLE);pick.putExtra(Intent.EXTRA_ALLOW_MULTIPLE,true);startActivityForResult(pick,31);});transfer=text("No transfers",14,"#AAAAAA");transfer.setPadding(0,dp(12),0,0);quick.addView(transfer);Button cancel=motionButton();cancel.setText("Cancel active transfer");addButton(quick,cancel);cancel.setOnClickListener(v->{if(link!=null)link.cancelActive();});Button history=motionButton();history.setText("Transfer history");addButton(quick,history);history.setOnClickListener(v->showRetryHistory());quick.addView(text("Received: Download/Synapse",12,"#AAAAAA"));
    TextView recent=text("Recent transfers",20,"#F5F5F5");drop.addView(recent);
    workspaceHistory=text("No transfers yet",14,"#AAAAAA");workspaceHistory.setPadding(dp(16),dp(18),dp(16),dp(18));workspaceHistory.setBackground(neuralBg(0xff151515,20,0xff242424));drop.addView(workspaceHistory);
    workspaceCancel=cancel;refreshWorkspaceHistory();
    root=clips;LinearLayout clip=card("UNIVERSAL CLIPBOARD",
        "Share copied text securely.");

    clipboardStatus=text("No incoming text",14,"#AAAAAA");
    

    Button pushClip=motionButton();
    pushClip.setText("Send clipboard to laptop");
    addButton(clip,pushClip);pushClip.setMinHeight(dp(96));pushClip.setBackground(neuralBg(0xff192832,20,0xff35566b));
    pushClip.setOnClickListener(v->sendClipboard());

    LinearLayout incoming=card("INCOMING TEXT","Text sent from your laptop appears here.");
    incoming.addView(clipboardStatus);clipboardStatus.setMinHeight(dp(100));clipboardStatus.setGravity(Gravity.CENTER_VERTICAL);
    Button pullClip=motionButton();
    pullClip.setText("Copy received text");
    addButton(incoming,pullClip);
    pullClip.setOnClickListener(v->copyIncomingClipboard());

    Button discardClip=motionButton();
    discardClip.setText("Discard pending text");
    addButton(incoming,discardClip);
    discardClip.setOnClickListener(v->clearClipboardExchange());


    root=alerts;LinearLayout notices=card("NEURAL NOTIFICATIONS",
        "Selected app alerts on your laptop. Message contents stay on your phone.");

    notificationStatus=text("Notification access required",14,"#AAAAAA");
    notices.addView(notificationStatus);

    notificationToggle=new WorkspaceSwitch(this);
    notificationToggle.setText("Enable notification sync");
    notificationToggle.setTextColor(Color.parseColor("#F5F5F5"));

    notificationToggle.setChecked(
        NeuralNotifications.prefs(this).getBoolean("enabled",false));

    notices.addView(notificationToggle);

    notificationToggle.setOnCheckedChangeListener((button,enabled)->{
        NeuralNotifications.clear();
        NeuralNotifications.prefs(this).edit()
            .putBoolean("enabled",enabled).apply();
        refreshNotificationStatus();
    });

    Button permission=motionButton();
    permission.setText("Manage notification access");
    addButton(notices,permission);

    permission.setOnClickListener(v->{
        startActivity(new Intent(
            android.provider.Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS));
    });

    Button chooseApps=motionButton();
    chooseApps.setText("Choose allowed apps");
    addButton(notices,chooseApps);
    chooseApps.setOnClickListener(v->chooseNotificationApps());

    workspaceApps=new LinearLayout(this);workspaceApps.setOrientation(1);alerts.addView(workspaceApps);
    refreshNotificationStatus();

    root=player;LinearLayout media=card("MEDIA LINK",
        "Control playback on your paired laptop.");

    mediaArt=new ImageView(this);mediaArt.setScaleType(ImageView.ScaleType.CENTER_CROP);mediaArt.setBackground(bg("#242424","#242424",24));mediaArt.setClipToOutline(true);mediaArt.setImageDrawable(new WorkspaceArt());mediaArt.setContentDescription("Media artwork");media.addView(mediaArt,new LinearLayout.LayoutParams(-1,dp(260)));
    mediaTitle=text("No available laptop player",20,"#F5F5F5");
    mediaTitle.setTypeface(null,Typeface.BOLD);
    media.addView(mediaTitle);

    mediaArtist=text("",14,"#AAAAAA");
    media.addView(mediaArtist);

    mediaSeek=new ObsidianSlider(this);
    mediaSeek.setMax(1000);
    media.addView(mediaSeek,new LinearLayout.LayoutParams(-1,dp(48)));

    mediaTime=text("—",12,"#83CFFF");
    media.addView(mediaTime);

    LinearLayout controls=new LinearLayout(this);
    controls.setGravity(Gravity.CENTER);

    mediaPrevious=motionButton();
    mediaPrevious.setText("⏮");mediaPrevious.setContentDescription("Previous");
    mediaPlay=motionButton();
    mediaPlay.setText("▶");mediaPlay.setContentDescription("Play");
    mediaNext=motionButton();
    mediaNext.setText("⏭");mediaNext.setContentDescription("Next");

    for(Button button:new Button[]{
            mediaPrevious,mediaPlay,mediaNext}){
        LinearLayout.LayoutParams bp=new LinearLayout.LayoutParams(0,-2,1);bp.setMargins(dp(4),0,dp(4),0);controls.addView(button,bp);
    }

    media.addView(controls);
    for(Button btt:new Button[]{mediaPrevious,mediaPlay,mediaNext}){
        btt.setTextSize(24); btt.setMinHeight(dp(64));
        btt.setBackground(neuralBg(btt==mediaPlay?0xff83cfff:0xff292929,32,0xff292929));
        btt.setTextColor(btt==mediaPlay?0xff081018:0xffeeeeee);
    }
    mediaTime.setTypeface(Typeface.MONOSPACE);

    mediaPrevious.setOnClickListener(v->mediaAction("previous",0));
    mediaNext.setOnClickListener(v->mediaAction("next",0));
    mediaPlay.setOnClickListener(v->{
        if(mediaState!=null)
            mediaAction(mediaState.optBoolean("playing")?
                "pause":"play",0);
    });

    mediaSeek.setOnSeekBarChangeListener(
        new SeekBar.OnSeekBarChangeListener(){
        public void onStartTrackingTouch(SeekBar bar){
            draggingMedia=true;
        }
        public void onProgressChanged(
                SeekBar bar,int value,boolean user){}
        public void onStopTrackingTouch(SeekBar bar){
            draggingMedia=false;
            if(mediaState==null)return;

            long duration=mediaState.optLong("duration");
            long position=mediaState.optLong("position");
            long target=duration*bar.getProgress()/1000;
            long offset=target-position;

            if(Math.abs(offset)>300000){
                Toast.makeText(MainActivity.this,
                    "Seek up to 5 minutes at a time",
                    Toast.LENGTH_SHORT).show();
                updateMedia(mediaState);
                return;
            }
            mediaAction("seek",offset);
        }
    });

    updateMedia(null);

        root=remote;LinearLayout controlCard=card(
            "NEURAL CONTROL",
            "Use your phone as a wireless touchpad and keyboard.");

        Button controlButton=motionButton();
        controlButton.setText("Open touchpad");
        controlButton.setOnClickListener(v -> openNeuralControl());
        addButton(controlCard,controlButton);relayButton(controlCard);
    workspaceRemote=remote;workspaceLauncher=controlCard;


    Switch phoneMediaToggle=new WorkspaceSwitch(this);
    phoneMediaToggle.setText("Allow laptop to control phone media");
    phoneMediaToggle.setTextColor(Color.parseColor("#F5F5F5"));
    phoneMediaToggle.setChecked(PhoneMedia.enabled(this));
    settings.addView(phoneMediaToggle);

    phoneMediaToggle.setOnCheckedChangeListener((button,enabled)->{
        if(enabled && !NeuralNotifications.permitted(this)){
            button.setChecked(false);
            Toast.makeText(this,
                "Grant notification access first",
                Toast.LENGTH_LONG).show();
            return;
        }

        getSharedPreferences("phone_media",0).edit()
            .putBoolean("enabled",enabled).apply();
    });

    settings.addView(text(
        "Shares active media information only. Disable anytime.",
        12,"#AAAAAA"));

 root=settings;LinearLayout network=card("SECURE PAIRING","Enter the pairing details from your laptop.");pairing=new EditText(this);pairing.setSingleLine(true);pairing.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD);pairing.setHint("Pairing details");pairing.setTextColor(Color.WHITE);pairing.setHintTextColor(Color.parseColor("#AAAAAA"));network.addView(pairing);Button connect=motionButton();connect.setText("Connect");addButton(network,connect);connect.setOnClickListener(v->startLink(pairing.getText().toString()));Button stop=motionButton();stop.setText("Forget device / disconnect");addButton(network,stop);stop.setOnClickListener(v->{getPreferences(0).edit().remove("pairing").apply();pairing.setText("");disconnect();});settings.addView(text("v0.9.3 • Workspace",12,"#AAAAAA"));
 LinearLayout nav=new LinearLayout(this);nav.setPadding(dp(4),dp(6),dp(4),dp(6));nav.setBackground(bg("#181818","#181818",24));LinearLayout.LayoutParams np=new LinearLayout.LayoutParams(-1,-2);np.setMargins(dp(8),dp(6),dp(8),dp(8));shell.addView(nav,np);
 LinearLayout[] pages={home,drop,clips,alerts,player,remote,settings};
 String[] names={"Home","Drop","Clip","Alerts","Media","Control"};
 Button[] tabs=new Button[6];final int[] current={0};
 java.util.function.IntConsumer show=index->{if(current[0]==5 && index!=5 && activeNeuralDialog!=null)activeNeuralDialog.dismiss();
 current[0]=index;title.setText(new String[]{"SYNAPSE","QuickDrop","Clipboard","Alerts","Media Link","Neural Control","Settings"}[index]);
 scroll.removeAllViews();scroll.addView(pages[index]);scroll.scrollTo(0,0);for(int j=0;j<6;j++)tabs[j].setSelected(j==index);
 if(index==1)refreshWorkspaceHistory();if(index==3)refreshWorkspaceApps();
 };
 for(int i=0;i<6;i++){final int index=i;Button tab=motionButton();tabs[i]=tab;tab.setText(names[i]);tab.setTextSize(10);tab.setPadding(0,0,0,0);tab.setMinWidth(0);tab.setMinimumWidth(0);navStyle(tab);LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(0,dp(52),1);lp.setMargins(dp(2),0,dp(2),0);nav.addView(tab,lp);tab.setOnClickListener(v->show.accept(index));}
 gear.setOnClickListener(v->show.accept(6));
 swipePage=direction->{if(current[0]<6)show.accept(Math.max(0,Math.min(5,current[0]+direction)));};
 show.accept(0);root=home;

    if(b==null) handleSharedIntent(getIntent());
 }

 String publishDownload(java.io.File file,String name) throws java.io.IOException {
    android.content.ContentResolver resolver=getContentResolver();
    android.content.ContentValues values=new android.content.ContentValues();
    values.put(android.provider.MediaStore.MediaColumns.DISPLAY_NAME,name);
    String ext=android.webkit.MimeTypeMap.getFileExtensionFromUrl(android.net.Uri.encode(name));
    String mime=android.webkit.MimeTypeMap.getSingleton().getMimeTypeFromExtension(ext.toLowerCase(java.util.Locale.ROOT));
    values.put(android.provider.MediaStore.MediaColumns.MIME_TYPE,mime==null?"application/octet-stream":mime);
    values.put(android.provider.MediaStore.MediaColumns.RELATIVE_PATH,Environment.DIRECTORY_DOWNLOADS+"/Synapse/");
    values.put(android.provider.MediaStore.MediaColumns.IS_PENDING,1);
    android.net.Uri uri=resolver.insert(android.provider.MediaStore.Downloads.EXTERNAL_CONTENT_URI,values);
    if(uri==null)throw new java.io.IOException("Cannot create public download");
    boolean published=false;
    try {
        try(java.io.InputStream in=new java.io.FileInputStream(file);java.io.OutputStream out=resolver.openOutputStream(uri,"w")){
            if(out==null)throw new java.io.IOException("Cannot open public download");
            byte[] buf=new byte[65536];int n;while((n=in.read(buf))!=-1)out.write(buf,0,n);
        }
        android.content.ContentValues ready=new android.content.ContentValues();
        ready.put(android.provider.MediaStore.MediaColumns.IS_PENDING,0);
        if(resolver.update(uri,ready,null,null)!=1)throw new java.io.IOException("Cannot publish download");
        published=true;
        String actual=name;
        try(android.database.Cursor c=resolver.query(uri,new String[]{android.provider.MediaStore.MediaColumns.DISPLAY_NAME},null,null,null)){
            if(c!=null&&c.moveToFirst())actual=c.getString(0);
        }catch(RuntimeException ignored){}
        return actual;
    }finally{if(!published)try{resolver.delete(uri,null,null);}catch(RuntimeException ignored){}}
 }
 boolean approveFile(String name,long size){java.util.concurrent.CountDownLatch latch=new java.util.concurrent.CountDownLatch(1);java.util.concurrent.atomic.AtomicBoolean yes=new java.util.concurrent.atomic.AtomicBoolean(false);runOnUiThread(()->{if(isFinishing()||isDestroyed()){latch.countDown();return;}android.app.AlertDialog dialog=new android.app.AlertDialog.Builder(this).setTitle("Incoming file").setMessage(name+" ("+size+" bytes)").setPositiveButton("Accept",(d,w)->yes.set(true)).setNegativeButton("Decline",null).create();dialog.setOnDismissListener(d->latch.countDown());dialog.show();handler.postDelayed(()->{if(dialog.isShowing())dialog.dismiss();},55000);});try{return latch.await(60,java.util.concurrent.TimeUnit.SECONDS)&&yes.get();}catch(InterruptedException e){Thread.currentThread().interrupt();return false;}}
 private String pendingNetworkPairing;

 @Override
 public void onRequestPermissionsResult(
     int requestCode, String[] permissions, int[] results) {

     super.onRequestPermissionsResult(
         requestCode, permissions, results);

     if(requestCode != 913 && requestCode != 914) return;

     String details = pendingNetworkPairing;
     pendingNetworkPairing = null;

     if(!localNetworkAllowed()){
         if(connection != null)
             connection.setText("Local network permission required");

         new android.app.AlertDialog.Builder(this)
             .setTitle("Local network access required")
             .setMessage("Synapse needs local network access to communicate with your paired laptop. You can grant it in Android app settings.")
             .setPositiveButton("Settings",(d,w)->{
                 Intent intent = new Intent(
                     android.provider.Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                     android.net.Uri.parse("package:"+getPackageName()));
                 startActivity(intent);
             })
             .setNegativeButton("Cancel",null)
             .show();
         return;
     }

     if(requestCode == 913) {
         openNeuralControl();
     } else if(details != null) {
         startLink(details);
     }
 }

 void startLink(String details){

 if(!localNetworkAllowed()){
     pendingNetworkPairing = details;
     requestPermissions(new String[]{LOCAL_NETWORK},914);
     return;
 }

 disconnect(); String[] p=details.trim().split(":"); if(p.length!=4||!p[0].matches("[0-9.]+")||!p[1].equals("8765")||!p[2].matches("[a-fA-F0-9]{64}")||!p[3].matches("[a-f0-9]{32}")){connection.setText("Invalid pairing details");return;}
 fingerprint=p[2].toLowerCase(java.util.Locale.ROOT); discoveredIp=null; final int session=generation; connection.setText("Connecting…"); startDiscovery(session);
 Link next=new Link(details,
new Link.Events(){

    public org.json.JSONArray notificationEvents(){
        if(generation!=session)
            return new org.json.JSONArray();

        return NeuralNotifications.drain(MainActivity.this);
    }

    public org.json.JSONObject phoneMedia(){
        if(generation!=session)return new org.json.JSONObject();
        return PhoneMedia.snapshot(MainActivity.this);
    }

    public void phoneMediaCommand(org.json.JSONObject command){
        runOnUiThread(()->{
            if(generation==session && link!=null)
                PhoneMedia.execute(MainActivity.this,command);
        });
    }

    public org.json.JSONObject mediaCommand(){
        if(generation!=session)return null;
        org.json.JSONObject command=pendingMedia;
        pendingMedia=null;
        return command;
    }

    public void mediaReceived(org.json.JSONObject state){
        runOnUiThread(()->{
            if(generation==session)updateMedia(state);
        });
    }

    String sendingClipboard;

    public String clipboardOutgoing(){
        sendingClipboard=outgoingClipboard;
        return sendingClipboard;
    }

    public void clipboardReceived(String value){
        runOnUiThread(()->{
            if(generation!=session)return;
            incomingClipboard=value;
            clipboardStatus.setText("Text received • Ready to copy");
        });
    }

    public void clipboardResult(boolean delivered){
        final String completed=sendingClipboard;

        runOnUiThread(()->{
            if(generation!=session)return;

            if(outgoingClipboard==completed){
                outgoingClipboard=null;
                clipboardStatus.setText(delivered?
                    "Delivered to laptop":
                    "Clipboard delivery unavailable");
            }
        });
    }

    public boolean approve(String name,long size){return approveFile(name,size);} public java.io.File nextFile(){return files.poll();}
    public void retryRecord(java.io.File file,boolean failed){
        saveRetry(file,failed);
    } public java.io.File downloadDir(){
        java.io.File dir=new java.io.File(getFilesDir(),"resume");
        dir.mkdirs();
        return dir;
    } public String publish(java.io.File file,String name) throws java.io.IOException {return publishDownload(file,name);} public void transfer(String s){runOnUiThread(()->{if(generation==session){transfer.setText(s);if(workspaceCancel!=null)workspaceCancel.setVisibility(s.startsWith("Sending:")||s.startsWith("Receiving:")?View.VISIBLE:View.GONE);neural.transferState(s);notifyTransfer(s);if(s.startsWith("Sent and")||s.startsWith("Received and")||s.startsWith("Declined:")||s.startsWith("Cancelled:")||s.startsWith("Failed;")){String h=s+"\n"+getPreferences(0).getString("history","");getPreferences(0).edit().putString("history",h.substring(0,Math.min(h.length(),12000))).apply();refreshWorkspaceHistory();}}});} public String telemetry(){return telemetry;} public String address(String fallback){String ip=discoveredIp;return ip==null?fallback:ip;} public void status(String s){runOnUiThread(()->{if(generation!=session||link==null)return;connection.setText(s);
NeuralNotifications.setLinked(s.startsWith("Connected"));
    if(!s.startsWith("Connected")){
        pendingMedia=null;
        updateMedia(null);




    }
neural.connectionState(s);if(s.startsWith("Connected"))getPreferences(0).edit().putString("pairing",details).apply();});}});link=next;new Thread(next).start();
 }
 void startDiscovery(int session){
 nsd=(android.net.nsd.NsdManager)getSystemService(NSD_SERVICE); resolving=false;
 discovery=new android.net.nsd.NsdManager.DiscoveryListener(){
 public void onDiscoveryStarted(String t){} public void onDiscoveryStopped(String t){} public void onStartDiscoveryFailed(String t,int e){} public void onStopDiscoveryFailed(String t,int e){}
 public void onServiceLost(android.net.nsd.NsdServiceInfo i){if(generation==session&&i.getServiceName().startsWith("Synapse-"+fingerprint.substring(0,12)))discoveredIp=null;}
 public void onServiceFound(android.net.nsd.NsdServiceInfo i){if(generation!=session||resolving||!i.getServiceName().startsWith("Synapse-"+fingerprint.substring(0,12)))return;resolving=true;try{nsd.resolveService(i,new android.net.nsd.NsdManager.ResolveListener(){public void onResolveFailed(android.net.nsd.NsdServiceInfo x,int e){if(generation==session)resolving=false;}public void onServiceResolved(android.net.nsd.NsdServiceInfo x){if(generation!=session)return;resolving=false;byte[] id=x.getAttributes().get("id");if(id!=null&&fingerprint.equals(new String(id,java.nio.charset.StandardCharsets.UTF_8))&&x.getHost() instanceof java.net.Inet4Address&&x.getPort()==8765)discoveredIp=x.getHost().getHostAddress();}});}catch(Exception e){resolving=false;}}
 };try{nsd.discoverServices("_synapse._tcp.",android.net.nsd.NsdManager.PROTOCOL_DNS_SD,discovery);}catch(Exception ignored){}
 }
 void stopDiscovery(){if(nsd!=null&&discovery!=null)try{nsd.stopServiceDiscovery(discovery);}catch(Exception ignored){}discovery=null;discoveredIp=null;}
 final Runnable refresh=new Runnable(){public void run(){Intent i=registerReceiver(null,new IntentFilter(Intent.ACTION_BATTERY_CHANGED));if(i!=null){int l=i.getIntExtra(BatteryManager.EXTRA_LEVEL,-1),s=i.getIntExtra(BatteryManager.EXTRA_SCALE,-1);int status=i.getIntExtra(BatteryManager.EXTRA_STATUS,-1);telemetry="{\"battery\":"+(l>=0&&s>0?Math.round(100f*l/s):-1)+",\"charging\":"+(status==2||status==5)+"}";battery.setText((l>=0&&s>0?Math.round(100f*l/s)+"%":"Unavailable")+((status==2||status==5)?" · Plugged in":""));}handler.postDelayed(this,5000);}};
 @Override protected void onStart(){super.onStart();if(neural!=null){neural.active=true;neural.invalidate();}handler.post(refresh);String saved=getPreferences(0).getString("pairing","");if(link==null&&!saved.isEmpty()){pairing.setText(saved);startLink(saved);}} void disconnect(){relayClose();if(activeNeuralDialog!=null)activeNeuralDialog.dismiss();pendingMedia=null;updateMedia(null);NeuralNotifications.setLinked(false);clearClipboardExchange();generation++;stopDiscovery();if(link!=null){link.close();link=null;}if(connection!=null)connection.setText("Disconnected");if(neural!=null)neural.connectionState("Disconnected");} @Override protected void onStop(){relayClose();if(activeNeuralDialog!=null)activeNeuralDialog.dismiss();handler.removeCallbacks(refresh);if(neural!=null)neural.active=false;super.onStop();}
 @Override protected void onDestroy(){
     if(activeNeuralDialog != null)
         activeNeuralDialog.dismiss();
     disconnect();
     super.onDestroy();
 }
 @Override protected void onActivityResult(int request,int result,Intent data){super.onActivityResult(request,result,data);if(request!=31||result!=RESULT_OK||data==null)return;java.util.ArrayList<android.net.Uri> uris=new java.util.ArrayList<>();if(data.getClipData()!=null){for(int i=0;i<data.getClipData().getItemCount();i++)uris.add(data.getClipData().getItemAt(i).getUri());}else if(data.getData()!=null)uris.add(data.getData());
    queueUris(uris);
 }
 void queueUris(java.util.ArrayList<android.net.Uri> uris){
    new Thread(()->{for(android.net.Uri uri:uris){java.io.File dir=null,file=null;try{String name="file";try(android.database.Cursor c=getContentResolver().query(uri,null,null,null,null)){if(c!=null&&c.moveToFirst()){int idx=c.getColumnIndex(android.provider.OpenableColumns.DISPLAY_NAME);if(idx>=0)name=c.getString(idx);}}if(name==null||name.isEmpty()||name.equals(".")||name.equals("..")||name.contains("/")||name.contains("\\"))name="file";dir=new java.io.File(getFilesDir(),java.util.UUID.randomUUID().toString());if(!dir.mkdir())throw new java.io.IOException("Cache unavailable");file=new java.io.File(dir,name);try(java.io.InputStream in=getContentResolver().openInputStream(uri);java.io.OutputStream out=new java.io.FileOutputStream(file)){byte[] buf=new byte[32768];int n;long total=0;while((n=in.read(buf))!=-1){total+=n;if(total>2147483648L)throw new java.io.IOException("File exceeds 2 GiB");out.write(buf,0,n);}}files.add(file);runOnUiThread(()->transfer.setText("File queued"));}catch(Exception e){if(file!=null)file.delete();if(dir!=null)dir.delete();runOnUiThread(()->transfer.setText("Unable to prepare file: "+e.getMessage()));}}}).start();}

 @Override protected void onNewIntent(Intent intent){
    super.onNewIntent(intent);
    setIntent(intent);
    handleSharedIntent(intent);
 }

 void handleSharedIntent(Intent intent){
    if(intent==null)return;

    String action=intent.getAction();
    if(!Intent.ACTION_SEND.equals(action)
       && !Intent.ACTION_SEND_MULTIPLE.equals(action))return;

    java.util.LinkedHashSet<android.net.Uri> unique=
        new java.util.LinkedHashSet<>();

    if(Intent.ACTION_SEND.equals(action)){
        android.net.Uri uri=intent.getParcelableExtra(
            Intent.EXTRA_STREAM);
        if(uri!=null)unique.add(uri);
    }else{
        java.util.ArrayList<android.net.Uri> incoming=
            intent.getParcelableArrayListExtra(
                Intent.EXTRA_STREAM);
        if(incoming!=null)unique.addAll(incoming);
    }

    if(intent.getClipData()!=null){
        for(int i=0;i<intent.getClipData().getItemCount();i++){
            android.net.Uri uri=intent.getClipData()
                .getItemAt(i).getUri();
            if(uri!=null)unique.add(uri);
        }
    }

    java.util.ArrayList<android.net.Uri> uris=
        new java.util.ArrayList<>();

    for(android.net.Uri uri:unique){
        if(uri!=null && "content".equals(uri.getScheme()))
            uris.add(uri);
    }

    if(uris.isEmpty()){
        Toast.makeText(this,
            "No supported files in this share",
            Toast.LENGTH_LONG).show();
        return;
    }

    if(link==null &&
       getPreferences(0).getString("pairing","").isEmpty()){
        new android.app.AlertDialog.Builder(this)
            .setTitle("Pair your laptop first")
            .setMessage("Connect Synapse to your laptop before sharing files.")
            .setPositiveButton("OK",null)
            .show();
        return;
    }

    new android.app.AlertDialog.Builder(this)
        .setTitle("QuickDrop")
        .setMessage("Send "+uris.size()+
            (uris.size()==1?" file":" files")+
            " to your paired laptop?")
        .setPositiveButton("Send",(dialog,which)->{
            transfer.setText("Preparing shared files...");
            queueUris(uris);
        })
        .setNegativeButton("Cancel",null)
        .show();
 }

 void setupNotifications(){
    android.app.NotificationManager manager=
        getSystemService(android.app.NotificationManager.class);

    android.app.NotificationChannel channel=
        new android.app.NotificationChannel(
            "quickdrop_transfers",
            "QuickDrop transfers",
            android.app.NotificationManager.IMPORTANCE_DEFAULT
        );

    channel.setDescription(
        "Verified file transfer completion alerts"
    );

    manager.createNotificationChannel(channel);

    if(Build.VERSION.SDK_INT>=33 &&
       checkSelfPermission(
           android.Manifest.permission.POST_NOTIFICATIONS
       )!=android.content.pm.PackageManager.PERMISSION_GRANTED &&
       !getPreferences(0).getBoolean("notificationAsked",false)){

        getPreferences(0).edit()
            .putBoolean("notificationAsked",true).apply();

        requestPermissions(new String[]{
            android.Manifest.permission.POST_NOTIFICATIONS
        },72);
    }
 }

 int notificationId=1000;

 void notifyTransfer(String status){
    boolean sent=status.startsWith("Sent and verified: ");
    boolean received=status.startsWith("Received and verified: ");

    if(!sent&&!received)return;

    if(Build.VERSION.SDK_INT>=33 &&
       checkSelfPermission(
           android.Manifest.permission.POST_NOTIFICATIONS
       )!=android.content.pm.PackageManager.PERMISSION_GRANTED)
        return;

    String filename=status.substring(status.indexOf(": ")+2);

    String message=filename+
        (sent?" • SHA-256 verified":
              " • Saved to Download/Synapse");

    Intent open=new Intent(this,MainActivity.class);
    open.setFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP|
                  Intent.FLAG_ACTIVITY_SINGLE_TOP);

    android.app.PendingIntent pending=
        android.app.PendingIntent.getActivity(
            this,0,open,
            android.app.PendingIntent.FLAG_UPDATE_CURRENT|
            android.app.PendingIntent.FLAG_IMMUTABLE
        );

    android.app.Notification notification=
        new android.app.Notification.Builder(
            this,"quickdrop_transfers")
        .setSmallIcon(android.R.drawable.stat_sys_download_done)
        .setLargeIcon(android.graphics.BitmapFactory.decodeResource(
            getResources(),R.mipmap.ic_launcher))
        .setColor(Color.parseColor("#282828"))
        .setContentTitle(sent?
            "QuickDrop • File sent":
            "QuickDrop • File received")
        .setContentText(message)
        .setStyle(new android.app.Notification.BigTextStyle()
            .bigText(message))
        .setContentIntent(pending)
        .setAutoCancel(true)
        .build();

    try{
        getSystemService(android.app.NotificationManager.class)
            .notify(++notificationId,notification);
    }catch(RuntimeException ignored){}
 }

    LinearLayout workspaceRemote,workspaceLauncher,workspaceApps;
    TextView workspaceHistory; Button workspaceCancel;
    void refreshWorkspaceHistory(){
        if(workspaceHistory!=null)workspaceHistory.setText(getPreferences(0).getString("history","No transfers yet"));
        if(workspaceCancel!=null && transfer!=null){String t=transfer.getText().toString();workspaceCancel.setVisibility(t.startsWith("Sending:")||t.startsWith("Receiving:")?View.VISIBLE:View.GONE);}
    }
    void refreshWorkspaceApps(){
        if(workspaceApps==null)return;
        workspaceApps.removeAllViews();
        android.content.pm.PackageManager pm=getPackageManager();
        Intent q=new Intent(Intent.ACTION_MAIN);q.addCategory(Intent.CATEGORY_LAUNCHER);
        java.util.TreeMap<String,android.content.pm.ResolveInfo> apps=new java.util.TreeMap<>(String.CASE_INSENSITIVE_ORDER);
        for(android.content.pm.ResolveInfo info:pm.queryIntentActivities(q,0)){
            String pkg=info.activityInfo.packageName;
            if(NeuralNotifications.allowedPackage(this,pkg))apps.put(info.loadLabel(pm).toString()+" • "+pkg,info);
        }
        java.util.HashSet<String> seen=new java.util.HashSet<>();
        for(android.content.pm.ResolveInfo info:apps.values()){
            String pkg=info.activityInfo.packageName;if(!seen.add(pkg))continue;
            LinearLayout row=new LinearLayout(this);row.setGravity(Gravity.CENTER_VERTICAL);row.setPadding(dp(12),dp(6),dp(12),dp(6));
            row.setBackground(neuralBg(0xff151515,16,0xff242424));
            ImageView icon=new ImageView(this);icon.setImageDrawable(info.loadIcon(pm));row.addView(icon,new LinearLayout.LayoutParams(dp(36),dp(36)));
            WorkspaceSwitch toggle=new WorkspaceSwitch(this);toggle.setText(info.loadLabel(pm));toggle.setTextColor(0xffeeeeee);toggle.setPadding(dp(12),0,0,0);
            toggle.setChecked(NeuralNotifications.prefs(this).getStringSet("apps",java.util.Collections.emptySet()).contains(pkg));
            toggle.setOnCheckedChangeListener((b,on)->{java.util.Set<String> chosen=new java.util.HashSet<>(NeuralNotifications.prefs(this).getStringSet("apps",java.util.Collections.emptySet()));if(on)chosen.add(pkg);else chosen.remove(pkg);NeuralNotifications.clear();NeuralNotifications.prefs(this).edit().putStringSet("apps",chosen).apply();refreshNotificationStatus();});
            row.addView(toggle,new LinearLayout.LayoutParams(0,dp(52),1));LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,-2);lp.topMargin=dp(6);workspaceApps.addView(row,lp);
        }
    }
    final class EmbeddedControl {
        View content; Runnable dismissed; boolean showing; boolean wasSecure;
        void setContentView(View v){content=v;}
        void setOnDismissListener(java.util.function.Consumer<EmbeddedControl> callback){dismissed=()->callback.accept(this);}
        boolean isShowing(){return showing;}
        void show(){
            if(workspaceRemote==null)return;
            showing=true;wasSecure=(getWindow().getAttributes().flags & android.view.WindowManager.LayoutParams.FLAG_SECURE)!=0;
            getWindow().addFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE);
            workspaceLauncher.setVisibility(View.GONE);
            workspaceRemote.addView(content,new LinearLayout.LayoutParams(-1,0,1));
        }
        void dismiss(){
            if(!showing)return;showing=false;
            ((android.view.inputmethod.InputMethodManager)getSystemService(INPUT_METHOD_SERVICE)).hideSoftInputFromWindow(content.getWindowToken(),0);
            workspaceRemote.removeView(content);workspaceLauncher.setVisibility(View.VISIBLE);
            if(!wasSecure)getWindow().clearFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE);
            if(dismissed!=null)dismissed.run();
        }
    }
    final class WorkspaceArt extends android.graphics.drawable.Drawable {
        android.graphics.Paint paint=new android.graphics.Paint(3);
        public void draw(android.graphics.Canvas c){float w=getBounds().width(),h=getBounds().height();c.save();c.translate(getBounds().left,getBounds().top);float x=w/2,y=h/2,r=Math.min(w,h)*.36f;paint.setShader(new android.graphics.RadialGradient(x,y,Math.max(1,r*1.5f),0xff29465b,0xff12171b,android.graphics.Shader.TileMode.CLAMP));c.drawRect(0,0,w,h,paint);paint.setShader(null);paint.setStyle(android.graphics.Paint.Style.STROKE);paint.setStrokeWidth(dp(1));paint.setColor(0xff385568);for(int i=1;i<=7;i++)c.drawCircle(x,y,r*i/7,paint);paint.setStyle(android.graphics.Paint.Style.FILL);paint.setColor(0xff83cfff);c.drawCircle(x,y,r*.24f,paint);paint.setColor(0xff151515);c.drawCircle(x,y,r*.07f,paint);c.restore();}
        public void setAlpha(int a){} public void setColorFilter(android.graphics.ColorFilter f){} public int getOpacity(){return android.graphics.PixelFormat.OPAQUE;}
    }
}


