
package com.hexane.synapse;

import android.content.*;
import android.media.MediaMetadata;
import android.media.session.*;
import android.os.SystemClock;
import org.json.JSONObject;
import java.util.List;

final class PhoneMedia {

    static boolean enabled(Context c){
        return c.getSharedPreferences("phone_media",0)
            .getBoolean("enabled",false);
    }

    static MediaController active(Context c){
        if(!enabled(c)||!NeuralNotifications.permitted(c))
            return null;

        try{
            MediaSessionManager manager=
                c.getSystemService(MediaSessionManager.class);

            List<MediaController> sessions=
                manager.getActiveSessions(new ComponentName(
                    c,NeuralNotifications.class));

            MediaController fallback=null;

            for(MediaController controller:sessions){
                PlaybackState state=controller.getPlaybackState();
                if(state==null)continue;

                if(state.getState()==PlaybackState.STATE_PLAYING)
                    return controller;

                if(fallback==null &&
                   state.getState()==PlaybackState.STATE_PAUSED)
                    fallback=controller;
            }

            return fallback;
        }catch(RuntimeException e){
            return null;
        }
    }

    static String clean(String value,int limit){
        if(value==null)return "";
        return value.substring(0,Math.min(value.length(),limit));
    }

    static JSONObject snapshot(Context c){
        JSONObject result=new JSONObject();

        try{
            MediaController controller=active(c);
            result.put("available",controller!=null);
            if(controller==null)return result;

            MediaMetadata m=controller.getMetadata();
            PlaybackState p=controller.getPlaybackState();

            if(p==null)return new JSONObject()
                .put("available",false);

            long actions=p.getActions();
            long duration=m==null?0:
                m.getLong(MediaMetadata.METADATA_KEY_DURATION);

            long position=Math.max(0,p.getPosition());

            boolean playing=
                p.getState()==PlaybackState.STATE_PLAYING;

            if(playing && p.getLastPositionUpdateTime()>0){
                position+=Math.max(0,(long)(
                    (SystemClock.elapsedRealtime()-
                    p.getLastPositionUpdateTime())*
                    p.getPlaybackSpeed()));
            }

            if(duration>0)position=Math.min(position,duration);

            result.put("player",controller.getPackageName());
            result.put("title",m==null?"":clean(
                m.getString(MediaMetadata.METADATA_KEY_TITLE),240));
            result.put("artist",m==null?"":clean(
                m.getString(MediaMetadata.METADATA_KEY_ARTIST),160));
            if(m!=null){try{android.graphics.Bitmap art=m.getBitmap(MediaMetadata.METADATA_KEY_ART);if(art==null)art=m.getBitmap(MediaMetadata.METADATA_KEY_ALBUM_ART);if(art==null)art=m.getBitmap(MediaMetadata.METADATA_KEY_DISPLAY_ICON);if(art!=null){float scale=Math.min(1f,192f/Math.max(art.getWidth(),art.getHeight()));android.graphics.Bitmap thumb=android.graphics.Bitmap.createScaledBitmap(art,Math.max(1,Math.round(art.getWidth()*scale)),Math.max(1,Math.round(art.getHeight()*scale)),true);java.io.ByteArrayOutputStream out=new java.io.ByteArrayOutputStream();thumb.compress(android.graphics.Bitmap.CompressFormat.JPEG,65,out);if(out.size()<=18000)result.put("art",android.util.Base64.encodeToString(out.toByteArray(),android.util.Base64.NO_WRAP));if(thumb!=art)thumb.recycle();}}catch(Exception ignored){}}
            result.put("playing",playing);
            result.put("position",position);
            result.put("duration",Math.max(0,duration));

            result.put("play",(actions &
                (PlaybackState.ACTION_PLAY |
                 PlaybackState.ACTION_PLAY_PAUSE))!=0);

            result.put("pause",(actions &
                (PlaybackState.ACTION_PAUSE |
                 PlaybackState.ACTION_PLAY_PAUSE))!=0);

            result.put("next",(actions &
                PlaybackState.ACTION_SKIP_TO_NEXT)!=0);

            result.put("previous",(actions &
                PlaybackState.ACTION_SKIP_TO_PREVIOUS)!=0);

            result.put("seek",(actions &
                PlaybackState.ACTION_SEEK_TO)!=0);

        }catch(Exception e){
            return new JSONObject();
        }

        return result;
    }

    static void execute(Context c,JSONObject command){
        if(command==null||!enabled(c))return;

        try{
            MediaController controller=active(c);

            if(controller==null ||
               !controller.getPackageName().equals(
                   command.optString("player")))return;

            PlaybackState state=controller.getPlaybackState();
            if(state==null)return;

            long a=state.getActions();
            MediaController.TransportControls controls=
                controller.getTransportControls();

            switch(command.optString("action")){
                case "play":
                    if((a & (PlaybackState.ACTION_PLAY |
                        PlaybackState.ACTION_PLAY_PAUSE))!=0)
                        controls.play();
                    break;

                case "pause":
                    if((a & (PlaybackState.ACTION_PAUSE |
                        PlaybackState.ACTION_PLAY_PAUSE))!=0)
                        controls.pause();
                    break;

                case "next":
                    if((a & PlaybackState.ACTION_SKIP_TO_NEXT)!=0)
                        controls.skipToNext();
                    break;

                case "previous":
                    if((a & PlaybackState.ACTION_SKIP_TO_PREVIOUS)!=0)
                        controls.skipToPrevious();
                    break;

                case "seek":
                    long target=command.optLong("position",-1);
                    MediaMetadata m=controller.getMetadata();
                    long duration=m==null?0:m.getLong(
                        MediaMetadata.METADATA_KEY_DURATION);

                    if((a & PlaybackState.ACTION_SEEK_TO)!=0 &&
                       target>=0 && duration>0 && target<=duration)
                        controls.seekTo(target);
                    break;
            }
        }catch(RuntimeException ignored){}
    }
}

