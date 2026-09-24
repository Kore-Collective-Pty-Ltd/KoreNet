package cloud.korenet.korekyc;

import java.io.File;
import java.io.IOException;
import java.util.HashSet;
import java.util.Set;

final class CaptureFiles {

	private CaptureFiles() {}

	static Set<String> snapshot(File... directories) throws IOException {
		Set<String> paths = new HashSet<>();
		for (File directory : directories) {
			if (directory == null || !directory.exists()) continue;
			File[] files = directory.listFiles();
			if (files == null) throw new IOException("Cannot inspect camera temporary directory");
			for (File file : files) {
				if (file.isFile() && file.getName().matches("JPEG_\\d{8}_\\d{6}_\\d+\\.jpg") &&
					directory.getCanonicalFile().equals(file.getCanonicalFile().getParentFile()) &&
					file.getName().equals(file.getCanonicalFile().getName())) {
					paths.add(file.getCanonicalPath());
				}
			}
		}
		return paths;
	}

	static void removeCreated(Set<String> existing, File... directories) throws IOException {
		Set<String> created = snapshot(directories);
		created.removeAll(existing);
		boolean deleted = true;
		for (String path : created) {
			File file = new File(path);
			if (!file.getAbsoluteFile().equals(file.getCanonicalFile())) {
				deleted = false;
				continue;
			}
			if (file.exists() && !file.delete()) deleted = false;
		}
		if (!deleted) throw new IOException("Camera temporary file cleanup failed");
	}
}