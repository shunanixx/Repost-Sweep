import java.io.*;

// Run under Android app_process. No listener, files, input injection or network.
public class Reader {
    static Class<?> type(String name) throws Exception { return Class.forName("android."+name); }
    static Object get(Object o,String method) throws Exception {
        return o.getClass().getMethod(method).invoke(o);
    }
    static void visit(Object node,StringBuilder xml,int depth) throws Exception {
        if(node==null || depth>80 || !(Boolean)get(node,"isVisibleToUser")) return;
        if(!"com.zhiliaoapp.musically".equals(String.valueOf(get(node,"getPackageName"))))
            throw new IllegalStateException("Unexpected package");
        String desc=String.valueOf(get(node,"getContentDescription"));
        if(desc.equals("null") || desc.isEmpty()) desc=String.valueOf(get(node,"getText"));
        if(desc.startsWith("Share video.")) desc="Share video.";
        switch(desc){
            case "Profile": case "Reposted videos": case "Send to": case "Copy link":
            case "Delete repost": case "Repost": case "Share video.": break;
            default: desc="";
        }
        String id=String.valueOf(get(node,"getViewIdResourceName"));
        if(!desc.isEmpty() || id.endsWith("/gq0")){
            Class<?> rect=type("graphics.Rect");
            Object box=rect.getConstructor().newInstance();
            node.getClass().getMethod("getBoundsInScreen",rect).invoke(node,box);
            xml.append("<node package='com.zhiliaoapp.musically' content-desc='").append(desc)
               .append("' resource-id='").append(id.endsWith("/gq0")?"/gq0":"")
               .append("' class='").append("android.widget.Button".equals(String.valueOf(get(node,"getClassName")))?"android.widget.Button":"")
               .append("' clickable='").append(get(node,"isClickable"))
               .append("' selected='").append(get(node,"isSelected"))
               .append("' enabled='").append(get(node,"isEnabled"))
               .append("' bounds='").append(get(box,"toShortString")).append("'/>");
        }
        int count=(Integer)get(node,"getChildCount");
        for(int i=0;i<count;i++) visit(node.getClass().getMethod("getChild",int.class).invoke(node,i),xml,depth+1);
    }
    public static void main(String[] args) throws Exception {
        type("os.Looper").getMethod("prepareMainLooper").invoke(null);
        Thread thread=(Thread)type("os.HandlerThread").getConstructor(String.class).newInstance("reader");
        thread.start();
        Object ui=type("app.UiAutomation").getConstructor(type("os.Looper"),type("app.IUiAutomationConnection"))
            .newInstance(get(thread,"getLooper"),type("app.UiAutomationConnection").getConstructor().newInstance());
        try {
            ui.getClass().getMethod("connect",int.class).invoke(ui,1);
            Object info=get(ui,"getServiceInfo");
            java.lang.reflect.Field flags=info.getClass().getField("flags");
            flags.setInt(info,flags.getInt(info)|16);
            ui.getClass().getMethod("setServiceInfo",info.getClass()).invoke(ui,info);
            BufferedReader input=new BufferedReader(new InputStreamReader(System.in));
            String request;
            while((request=input.readLine())!=null){
                Object root=get(ui,"getRootInActiveWindow");
                StringBuilder xml=new StringBuilder("<hierarchy>");
                if(root!=null && "video".equals(request)){
                    java.util.List<?> matches=(java.util.List<?>)root.getClass()
                        .getMethod("findAccessibilityNodeInfosByText",String.class)
                        .invoke(root,"Share video.");
                    for(Object match:matches) visit(match,xml,80);
                    if(matches.isEmpty()) visit(root,xml,0);
                } else visit(root,xml,0);
                System.out.println(xml.append("</hierarchy>"));
            }
        } finally {
            try { get(ui,"disconnect"); } finally { get(thread,"quit"); }
        }
    }
}
