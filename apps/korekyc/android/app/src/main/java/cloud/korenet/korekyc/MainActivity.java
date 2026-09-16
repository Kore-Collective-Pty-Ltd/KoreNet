package cloud.korenet.korekyc;

import com.getcapacitor.BridgeActivity;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import android.os.Bundle;
import android.os.Environment;
import android.view.WindowManager;
import java.io.File;
import java.io.IOException;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;

public class MainActivity extends BridgeActivity {
	@Override
	public void onCreate(Bundle savedInstanceState) {
		getWindow().setFlags(WindowManager.LayoutParams.FLAG_SECURE, WindowManager.LayoutParams.FLAG_SECURE);
		registerPlugin(CapturePrivacy.class);
		super.onCreate(savedInstanceState);
	}

	@CapacitorPlugin(name = "CapturePrivacy")
	public static class CapturePrivacy extends Plugin {
		private String captureId;
		private Set<String> existingFiles;

		private Set<String> cameraFiles() throws IOException {
			Set<String> paths = new HashSet<>();
			File[] directories = { getContext().getCacheDir(), getContext().getExternalFilesDir(Environment.DIRECTORY_PICTURES) };
			for (File directory : directories) {
				if (directory == null) continue;
				File[] files = directory.listFiles();
				if (files == null) throw new IOException("Cannot inspect camera temporary directory");
				for (File file : files) {
					if (file.isFile() && file.getName().matches("JPEG_\\d{8}_\\d{6}_\\d+\\.jpg") &&
						directory.getCanonicalFile().equals(file.getCanonicalFile().getParentFile())) {
						paths.add(file.getCanonicalPath());
					}
				}
			}
			return paths;
		}

		@PluginMethod
		public synchronized void beginCapture(PluginCall call) {
			if (captureId != null) { call.reject("A camera capture is already active"); return; }
			try {
				existingFiles = cameraFiles();
				captureId = UUID.randomUUID().toString();
				JSObject result = new JSObject();
				result.put("captureId", captureId);
				call.resolve(result);
			} catch (IOException error) { call.reject("Cannot prepare camera file cleanup", error); }
		}

		@PluginMethod
		public synchronized void endCapture(PluginCall call) {
			if (captureId == null || !captureId.equals(call.getString("captureId"))) {
				call.reject("Camera capture does not match"); return;
			}
			try {
				Set<String> createdFiles = cameraFiles();
				createdFiles.removeAll(existingFiles);
				boolean deleted = true;
				for (String path : createdFiles) {
					File file = new File(path);
					if (file.exists() && !file.delete()) deleted = false;
				}
				if (!deleted) throw new IOException("Camera temporary file cleanup failed");
				captureId = null;
				existingFiles = null;
				call.resolve();
			} catch (IOException error) { call.reject("Camera temporary file cleanup failed", error); }
		}
	}
}
