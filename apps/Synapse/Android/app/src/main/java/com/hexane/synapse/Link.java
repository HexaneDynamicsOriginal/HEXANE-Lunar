package com.hexane.synapse;
import javax.net.ssl.*; import java.security.*; import java.security.cert.*; import java.net.*; import java.io.*; import java.nio.charset.StandardCharsets;
final class Link implements Runnable {
 interface Events {
    org.json.JSONArray notificationEvents();
    org.json.JSONObject phoneMedia();
    void phoneMediaCommand(org.json.JSONObject command);
    org.json.JSONObject mediaCommand();
    void mediaReceived(org.json.JSONObject state);
    String clipboardOutgoing();
    void clipboardReceived(String text);
    void clipboardResult(boolean delivered);

    void retryRecord(File file, boolean failed);
     void status(String s); String telemetry(); String address(String fallback); java.io.File nextFile(); java.io.File downloadDir(); String publish(File file,String name) throws IOException; void transfer(String status); boolean approve(String name,long size); }
 final String details; final Events events; volatile boolean stopped,cancelled,receiving;
 volatile boolean receivingCancelled;

 void cancelActive(){
    if(receiving)receivingCancelled=true;
    else cancelled=true;
 }
 volatile Socket socket;
 volatile String verifiedHost, relayRequest, relayReply;

 private volatile String pinnedRdp="";
 String currentPin(){return !stopped && verifiedHost!=null?pinnedRdp:"";}
 String verifiedAddress() {
     return verifiedHost;
 }

 Link(String d,Events e){details=d;events=e;}
 void close(){
    stopped=true;
    verifiedHost=null;
    final Socket closing=socket;
    if(closing!=null){
        new Thread(()->{
            try{closing.close();}
            catch(IOException ignored){}
        },"Synapse-Close").start();
    }
}
 public void run(){while(!stopped){verifiedHost=null;pinnedRdp="";boolean firstPoll=true;try{
 String[] p=details.trim().split(":"); if(p.length!=4||!p[0].matches("[0-9.]+")||!p[1].equals("8765")||!p[2].matches("[a-fA-F0-9]{64}")||!p[3].matches("[a-f0-9]{32}"))throw new IOException("Invalid pairing details");
 SSLContext ctx=SSLContext.getInstance("TLS"); ctx.init(null,new TrustManager[]{new X509TrustManager(){public X509Certificate[] getAcceptedIssuers(){return new X509Certificate[0];} public void checkClientTrusted(X509Certificate[] c,String a)throws CertificateException{throw new CertificateException();} public void checkServerTrusted(X509Certificate[] c,String a)throws CertificateException{try{if(c.length==0)throw new CertificateException();c[0].checkValidity();byte[] digest=MessageDigest.getInstance("SHA-256").digest(c[0].getEncoded());StringBuilder hex=new StringBuilder();for(byte b:digest)hex.append(String.format(java.util.Locale.ROOT,"%02x",b&255));if(!hex.toString().equalsIgnoreCase(p[2]))throw new CertificateException("Fingerprint mismatch");}catch(GeneralSecurityException e){throw new CertificateException(e);}}}},new SecureRandom());
 try(SSLSocket s=(SSLSocket)ctx.getSocketFactory().createSocket()){socket=s;if(stopped)return;s.connect(new InetSocketAddress(events.address(p[0]),8765),5000);s.setSoTimeout(75000);s.startHandshake(); BufferedReader in=new BufferedReader(new InputStreamReader(s.getInputStream(),StandardCharsets.UTF_8)); BufferedWriter out=new BufferedWriter(new OutputStreamWriter(s.getOutputStream(),StandardCharsets.UTF_8));out.write(p[3]+"\n");out.flush();if(!"OK".equals(in.readLine()))throw new IOException("Pairing rejected");verifiedHost=s.getInetAddress().getHostAddress();
events.status("Connected • TLS verified");while(!stopped){java.io.File file=events.nextFile(); if(file!=null) sendFile(file,in,out); 
    org.json.JSONObject poll=new org.json.JSONObject(events.telemetry());
    String clip=events.clipboardOutgoing();
    poll.put("clipboard_v",1); if(firstPoll)poll.put("rdp_info",1);
    String ticket=relayRequest;if(ticket!=null)poll.put("relay_ticket",ticket);
    poll.put("media_v",1);
    poll.put("phone_media_v",1);
    poll.put("phone_media",events.phoneMedia());
    org.json.JSONObject mediaCommand=events.mediaCommand();
    if(mediaCommand!=null)
        poll.put("media_command",mediaCommand);
    org.json.JSONArray notices=events.notificationEvents();
    if(notices.length()>0)
        poll.put("notifications_v",1).put("notifications",notices);
    if(clip!=null){
        poll.put("clipboard",android.util.Base64.encodeToString(
            clip.getBytes(StandardCharsets.UTF_8),
            android.util.Base64.NO_WRAP));
    }
    line(out,poll.toString());
    String reply=in.readLine();
    if(reply==null)throw new IOException("Connection lost");
    if(!"OK".equals(reply)){
        org.json.JSONObject message=new org.json.JSONObject(reply);
        if(firstPoll){
            firstPoll=false;
            String hexPin=message.optString("rdp_pin","");
            if(hexPin.matches("[a-f0-9]{64}"))pinnedRdp=hexPin;
        }
        if(ticket!=null&&ticket.equals(message.optString("relay_ack")))relayReply=ticket;
        if(message.optInt("phone_media_v")==1){
            events.phoneMediaCommand(
                message.optJSONObject("phone_media_command"));
        }
        if(message.optInt("media_v")==1){
            events.mediaReceived(message.optJSONObject("media"));
        }
        if(message.has("clipboard_v")){
            if(clip!=null)
                events.clipboardResult(message.optBoolean("clipboard_ack"));
            if(message.has("clipboard")){
                String encoded=message.getString("clipboard");
                if(encoded.length()<=87384){
                    byte[] bytes=android.util.Base64.decode(
                        encoded,android.util.Base64.DEFAULT);
                    if(bytes.length>0 && bytes.length<=65536)
                        events.clipboardReceived(
                            new String(bytes,StandardCharsets.UTF_8));
                }
            }
        }else{
            if(clip!=null)events.clipboardResult(false);
            receiveFile(message,in,out);
        }
    }else if(clip!=null)events.clipboardResult(false);
Thread.sleep(3000);}}
 }catch(Exception e){if(!stopped)events.status("Disconnected • "+e.getClass().getSimpleName()+": "+e.getMessage());}finally{verifiedHost=null;pinnedRdp="";try{if(socket!=null)socket.close();}catch(IOException ignored){}} if(!stopped)try{Thread.sleep(3000);}catch(InterruptedException e){return;}}}
 static void line(BufferedWriter out,String s)throws IOException{out.write(s);out.write("\n");out.flush();}
 static String hex(byte[] bytes){StringBuilder b=new StringBuilder();for(byte x:bytes)b.append(String.format(java.util.Locale.ROOT,"%02x",x&255));return b.toString();}
 static String progress(String direction,long count,long size,long start){double rate=count/Math.max(.001,(System.nanoTime()-start)/1e9);return String.format(java.util.Locale.ROOT,"%s: %.0f%% • %.2f MiB/s • %.0fs left",direction,100.0*count/Math.max(1,size),rate/1048576,(size-count)/Math.max(1,rate));}

 static final int BLOCK=1048576;
 static final long LIMIT=2147483648L;

 static String digestFile(File file,long length)throws Exception{
    MessageDigest md=MessageDigest.getInstance("SHA-256");
    try(InputStream in=new FileInputStream(file)){
        byte[] buf=new byte[32768];
        long remaining=length;
        while(remaining>0){
            int n=in.read(buf,0,(int)Math.min(buf.length,remaining));
            if(n<0)throw new IOException("File changed");
            md.update(buf,0,n);
            remaining-=n;
        }
    }
    return hex(md.digest());
 }

 void sendFile(File file,BufferedReader in,BufferedWriter out)throws Exception{
    boolean finished=false;
    cancelled=false;
    events.retryRecord(file,true);

    try{
        long size=file.length();
        if(!file.isFile()||size>LIMIT)
            throw new IOException("Invalid source file");

        String id=digestFile(file,size);

        line(out,new org.json.JSONObject()
            .put("file",file.getName())
            .put("size",size)
            .put("sha256",id)
            .put("resume",1).toString());

        String reply=in.readLine();

        if("DECLINE".equals(reply)){
            finished=true;
            events.transfer("Declined: "+file.getName());
            return;
        }

        if(reply==null||!reply.startsWith("READY "))
            throw new IOException("Resume negotiation failed");

        String[] parts=reply.split(" ");
        if(parts.length!=3)
            throw new IOException("Invalid resume response");

        long offset=Long.parseLong(parts[1]);

        if(offset<0||offset>size)
            throw new IOException("Invalid resume offset");

        if(!digestFile(file,offset).equals(parts[2])){
            line(out,"RESET");
            offset=0;
        }else{
            line(out,"START");
        }

        if(!"ACK".equals(in.readLine()))
            throw new IOException("Resume rejected");

        long count=offset;
        long start=System.nanoTime();

        if(offset>0)
            events.transfer("Resuming: "+offset+" bytes retained");

        try(RandomAccessFile src=new RandomAccessFile(file,"r")){
            src.seek(offset);
            byte[] buf=new byte[32768];

            while(count<size){
                if(cancelled){
                    line(out,"CANCEL");
                    if(!"CANCELLED".equals(in.readLine()))
                        throw new IOException("Cancellation not confirmed");
                    finished=true;
                    events.transfer("Cancelled: "+file.getName());
                    return;
                }

                long boundary=Math.min(size, count+BLOCK);

                while(count<boundary){
                    int n=src.read(buf,0,
                        (int)Math.min(buf.length,boundary-count));
                    if(n<0)throw new IOException("File changed");

                    line(out,android.util.Base64.encodeToString(
                        buf,0,n,android.util.Base64.NO_WRAP));

                    count+=n;
                    events.transfer(progress("Sending",count,size,start));
                }

                reply=in.readLine();

                if("CANCELLED".equals(reply)){
                    finished=true;
                    events.transfer("Cancelled: "+file.getName());
                    return;
                }

                if(!"ACK".equals(reply))
                    throw new IOException("Checkpoint interrupted");
            }
        }

        if(cancelled){
            line(out,"CANCEL");
            if(!"CANCELLED".equals(in.readLine()))
                throw new IOException("Cancellation not confirmed");
            finished=true;
            events.transfer("Cancelled: "+file.getName());
            return;
        }

        line(out,"FINISH");

        reply=in.readLine();

        if("CANCELLED".equals(reply)){
            finished=true;
            events.transfer("Cancelled: "+file.getName());
            return;
        }

        if(!"DONE".equals(reply))
            throw new IOException("Verification failed");

        finished=true;
        events.transfer("Sent and verified: "+file.getName());

    }finally{
        if(finished){
            events.retryRecord(file,false);
            File parent=file.getParentFile();
            file.delete();
            parent.delete();
        }else{
            events.retryRecord(file,true);
            events.transfer("Failed; cached copy retained: "+file.getName());
        }
    }
 }

 void receiveFile(org.json.JSONObject d,BufferedReader in,BufferedWriter out)throws Exception{
    String name=d.getString("file");
    String id=d.getString("sha256");
    long size=d.getLong("size");

    if(name.isEmpty()||name.equals(".")||name.equals("..")
        ||name.contains("/")||name.contains("\\")
        ||size<0||size>LIMIT
        ||!id.matches("[a-f0-9]{64}")
        ||d.optInt("resume")!=1)
        throw new IOException("Invalid resume offer");

    if(!events.approve(name,size)){
        line(out,"DECLINE");
        events.transfer("Declined: "+name);
        return;
    }

    File dir=events.downloadDir();
    if(dir==null)throw new IOException("Storage unavailable");
    dir.mkdirs();

    String key=hex(MessageDigest.getInstance("SHA-256")
        .digest((id+":"+size+":"+name)
        .getBytes(StandardCharsets.UTF_8)));

    File temp=new File(dir,"resume-"+key+".part");

    receivingCancelled=false;
    receiving=true;

    try(RandomAccessFile dest=new RandomAccessFile(temp,"rw")){
        if(dest.length()>size)dest.setLength(0);

        long count=dest.length();

        line(out,"READY "+count+" "+digestFile(temp,count));

        String command=in.readLine();

        if("RESET".equals(command)){
            dest.setLength(0);
            count=0;
        }else if(!"START".equals(command)){
            throw new IOException("Invalid resume command");
        }

        dest.seek(count);
        line(out,"ACK");

        long start=System.nanoTime();

        if(count>0)
            events.transfer("Resuming: "+count+" bytes retained");

        while(count<size){
            long boundary=Math.min(size,count+BLOCK);

            while(count<boundary){
                String raw=in.readLine();

                if("CANCEL".equals(raw)){
                    dest.close();
                    temp.delete();
                    line(out,"CANCELLED");
                    events.transfer("Cancelled: "+name);
                    return;
                }

                if(raw==null||raw.length()>50000)
                    throw new IOException("Connection interrupted");

                byte[] chunk=android.util.Base64.decode(
                    raw,android.util.Base64.DEFAULT);

                if(chunk.length==0||count+chunk.length>boundary)
                    throw new IOException("Invalid chunk");

                dest.write(chunk);
                count+=chunk.length;
                events.transfer(progress("Receiving",count,size,start));
            }

            dest.getFD().sync();

            if(receivingCancelled){
                dest.close();
                temp.delete();
                line(out,"CANCELLED");
                events.transfer("Cancelled: "+name);
                return;
            }

            line(out,"ACK");
        }

        command=in.readLine();

        if("CANCEL".equals(command)||receivingCancelled){
            dest.close();
            temp.delete();
            line(out,"CANCELLED");
            events.transfer("Cancelled: "+name);
            return;
        }

        if(!"FINISH".equals(command))
            throw new IOException("Transfer interrupted");

        if(!id.equals(digestFile(temp,size))){
            dest.close();
            temp.delete();
            line(out,"BADHASH");
            throw new IOException("Checksum mismatch");
        }

        receiving=false;
        dest.close();

        String saved=events.publish(temp,name);
        temp.delete();

        line(out,"DONE");
        events.transfer("Received and verified: "+saved);

    }catch(Exception ex){
        if(receivingCancelled){
            temp.delete();
            events.transfer("Cancelled: "+name);
        }else{
            events.transfer("Failed; partial retained: "+name);
        }
        throw ex;
    }finally{
        receiving=false;
        receivingCancelled=false;
    }
 }
}

