package com.hexane.synapse;

import android.app.Notification;
import android.app.NotificationManager;
import android.content.Context;
import android.content.ComponentName;
import android.content.SharedPreferences;
import android.service.notification.NotificationListenerService;
import android.service.notification.StatusBarNotification;
import android.os.SystemClock;
import java.util.*;
import org.json.JSONArray;

public class NeuralNotifications extends NotificationListenerService {

    private static final Object LOCK = new Object();
    private static final ArrayDeque<Event> pending = new ArrayDeque<>();
    private static final LinkedHashMap<String,Long> seen =
        new LinkedHashMap<>();

    private static volatile boolean linked = false;
    private static volatile boolean listenerReady = false;

    private static final class Event {
        final String pkg;
        final long time;

        Event(String pkg) {
            this.pkg = pkg;
            this.time = SystemClock.elapsedRealtime();
        }
    }

    static SharedPreferences prefs(Context context) {
        return context.getSharedPreferences("neural_notifications",0);
    }

    static boolean permitted(Context context) {
        NotificationManager manager =
            context.getSystemService(NotificationManager.class);

        return manager.isNotificationListenerAccessGranted(
            new ComponentName(context,NeuralNotifications.class));
    }

    static void setLinked(boolean value) {
        synchronized(LOCK) {
            linked = value;
            if(!value) pending.clear();
        }
    }

    static void clear() {
        synchronized(LOCK) {
            pending.clear();
        }
    }

    static boolean allowedPackage(Context context,String pkg) {
        if(pkg.equals(context.getPackageName())) return false;

        String lower = pkg.toLowerCase(Locale.ROOT);

        for(String blocked : new String[]{
            "authenticator","password","bitwarden","1password",
            "bank","wallet","payment","systemui","permissioncontroller"
        }) {
            if(lower.contains(blocked)) return false;
        }

        return true;
    }

    @Override public void onListenerConnected() {
        super.onListenerConnected();
        synchronized(LOCK) {
            pending.clear();
            seen.clear();
            listenerReady = true;

            StatusBarNotification[] existing = getActiveNotifications();

            if(existing != null) {
                for(StatusBarNotification item : existing) {
                    seen.put(item.getKey(),SystemClock.elapsedRealtime());
                }
            }
        }
    }

    @Override public void onListenerDisconnected() {
        listenerReady = false;
        clear();
        super.onListenerDisconnected();
    }

    @Override public void onDestroy() {
        listenerReady = false;
        clear();
        super.onDestroy();
    }

    @Override public void onNotificationPosted(StatusBarNotification item) {
        if(item == null || item.getNotification() == null) return;

        String pkg = item.getPackageName();
        Notification n = item.getNotification();

        if(!allowedPackage(this,pkg)) return;

        if((n.flags & Notification.FLAG_ONGOING_EVENT) != 0 ||
           (n.flags & Notification.FLAG_GROUP_SUMMARY) != 0 ||
           (n.flags & Notification.FLAG_FOREGROUND_SERVICE) != 0)
            return;

        if(n.visibility == Notification.VISIBILITY_SECRET) return;

        if(Notification.CATEGORY_SYSTEM.equals(n.category) ||
           Notification.CATEGORY_SERVICE.equals(n.category) ||
           Notification.CATEGORY_ERROR.equals(n.category))
            return;

        synchronized(LOCK) {
            if(!linked || !listenerReady ||
               !prefs(this).getBoolean("enabled",false)) return;

            Set<String> selected = prefs(this).getStringSet(
                "apps",Collections.emptySet());

            if(!selected.contains(pkg)) return;

            long now = SystemClock.elapsedRealtime();

            Long previous = seen.get(item.getKey());

            if(previous != null && now-previous < 60000) return;

            seen.put(item.getKey(),now);

            while(seen.size()>512) {
                seen.remove(seen.keySet().iterator().next());
            }

            while(pending.size()>=20) pending.removeFirst();

            // Never read notification extras, titles, bodies,
            // sender names, actions or authentication codes.
            pending.addLast(new Event(pkg));
        }
    }

    static JSONArray drain(Context context) {
        JSONArray result = new JSONArray();

        synchronized(LOCK) {
            if(!linked || !listenerReady ||
               !permitted(context) ||
               !prefs(context).getBoolean("enabled",false)) {
                pending.clear();
                return result;
            }

            Set<String> selected = prefs(context).getStringSet(
                "apps",Collections.emptySet());

            long now = SystemClock.elapsedRealtime();

            while(!pending.isEmpty() && result.length()<5) {
                Event event = pending.removeFirst();

                if(now-event.time>15000 ||
                   !selected.contains(event.pkg) ||
                   !allowedPackage(context,event.pkg)) continue;

                try {
                    android.content.pm.PackageManager pm =
                        context.getPackageManager();

                    String label = pm.getApplicationLabel(
                        pm.getApplicationInfo(event.pkg,0)).toString();

                    label = label.replaceAll("\\p{Cntrl}"," ").trim();

                    if(label.length()>80) label=label.substring(0,80);

                    if(!label.isEmpty()) result.put(label);

                } catch(Exception ignored) {}
            }
        }

        return result;
    }
}

