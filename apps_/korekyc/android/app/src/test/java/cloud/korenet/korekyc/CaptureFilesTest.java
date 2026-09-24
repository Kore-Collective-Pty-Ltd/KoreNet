package cloud.korenet.korekyc;

import static org.junit.Assert.*;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.util.Set;
import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;

public class CaptureFilesTest {
	@Rule public TemporaryFolder temporary = new TemporaryFolder();

	@Test public void missingFirstUseDirectoryIsEmptyAndLaterCaptureIsRemoved() throws Exception {
		File pictures = new File(temporary.getRoot(), "Pictures");
		Set<String> before = CaptureFiles.snapshot(pictures, null);
		assertTrue(before.isEmpty());
		assertTrue(pictures.mkdir());
		File captured = image(pictures, "JPEG_20260917_090000_123.jpg");
		CaptureFiles.removeCreated(before, pictures);
		assertFalse(captured.exists());
	}

	@Test public void previousPhotosAndUnrelatedFilesArePreserved() throws Exception {
		File pictures = temporary.newFolder("Pictures");
		File previous = image(pictures, "JPEG_20260917_090000_123.jpg");
		File unrelated = image(pictures, "document.jpg");
		Set<String> before = CaptureFiles.snapshot(pictures);
		File captured = image(pictures, "JPEG_20260917_090001_456.jpg");
		CaptureFiles.removeCreated(before, pictures);
		assertTrue(previous.exists());
		assertTrue(unrelated.exists());
		assertFalse(captured.exists());
	}

	@Test public void cancellationWithNoNewFilesIsSafeAndRepeatable() throws Exception {
		File pictures = temporary.newFolder("Pictures");
		Set<String> before = CaptureFiles.snapshot(pictures);
		CaptureFiles.removeCreated(before, pictures);
		CaptureFiles.removeCreated(before, pictures);
		assertTrue(CaptureFiles.snapshot(pictures).isEmpty());
	}

	@Test public void invalidDirectoryIsNotReportedAsSuccessfulCleanup() throws Exception {
		File notDirectory = temporary.newFile("not-a-directory");
		assertThrows(IOException.class, () -> CaptureFiles.snapshot(notDirectory));
	}

	@Test public void canonicalPathEscapeIsExcluded() throws Exception {
		File pictures = temporary.newFolder("Pictures");
		File outside = temporary.newFile("outside.jpg");
		File escaped = new File(pictures, "JPEG_20260917_090000_123.jpg") {
			@Override public boolean isFile() { return true; }
			@Override public File getCanonicalFile() throws IOException { return outside.getCanonicalFile(); }
		};
		File directory = new File(pictures.getPath()) {
			@Override public File[] listFiles() { return new File[] { escaped }; }
		};
		assertTrue(CaptureFiles.snapshot(directory).isEmpty());
		assertTrue(outside.exists());
	}

	@Test public void cleanupFailureIsReportedAndCanBeRetried() throws Exception {
		File pictures = temporary.newFolder("Pictures");
		Set<String> before = CaptureFiles.snapshot(pictures);
		File captured = image(pictures, "JPEG_20260917_090000_123.jpg");
		File unavailable = new File(pictures.getPath()) {
			@Override public File[] listFiles() { return null; }
		};
		assertThrows(IOException.class, () -> CaptureFiles.removeCreated(before, unavailable));
		assertTrue(captured.exists());
		CaptureFiles.removeCreated(before, pictures);
		assertFalse(captured.exists());
	}

	private File image(File directory, String name) throws IOException {
		return Files.write(new File(directory, name).toPath(), new byte[] { 1, 2, 3 }).toFile();
	}
}