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

		private File[] cameraDirectories() {
			return new File[] { getContext().getCacheDir(), getContext().getExternalFilesDir(Environment.DIRECTORY_PICTURES) };
		}

		@PluginMethod
		public synchronized void beginCapture(PluginCall call) {
			if (captureId != null) { call.reject("A camera capture is already active"); return; }
			try {
				existingFiles = CaptureFiles.snapshot(cameraDirectories());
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
				CaptureFiles.removeCreated(existingFiles, cameraDirectories());
				captureId = null;
				existingFiles = null;
				call.resolve();
			} catch (IOException error) { call.reject("Camera temporary file cleanup failed", error); }
		}
	}
}
