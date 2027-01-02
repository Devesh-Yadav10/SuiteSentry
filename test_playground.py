"""Exercise the real self-contained page when Google Chrome is installed."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


class BrowserTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("google-chrome") and
                         (not hasattr(os, "getuid") or os.getuid() != 0),
                         "requires a sandboxed Chrome installation")
    def test_playground(self):
        page = Path("docs/playground.html").read_text(encoding="utf-8")
        check = """
<script>
(async () => {
  const counts = () => Array.from(document.querySelectorAll('strong'), e=>e.textContent).join();
  if(counts() !== '1,1,1,0') throw Error('sample mismatch');
  // Chrome's virtual clock can expire before native file reads complete.
  // Supply the synthetic bytes in a microtask, keeping FileList, decoding,
  // parsing, comparison, rendering and invalid-input handling in the browser.
  const buffers = new Map();
  const nativeRead = File.prototype.arrayBuffer;
  File.prototype.arrayBuffer = function() {
    if (!buffers.has(this.name)) return nativeRead.call(this);
    return Promise.resolve(buffers.get(this.name));
  };
  function choose(id, data) {
    const transfer = new DataTransfer();
    for(const xml of data) {
      const name = 'report-' + buffers.size + '.xml';
      buffers.set(name, new TextEncoder().encode(xml).buffer);
      transfer.items.add(new File([xml], name));
    }
    get(id).files = transfer.files;
  }
  const xml = mark => '<testsuite><testcase name="&lt;img&gt;">'+mark+'</testcase></testsuite>';
  choose('before',[xml('')]);
  choose('after',[xml(''),xml('<skipped/>')]);
  await get('compare').onclick();
  if(counts() !== '0,0,0,1' || document.querySelector('img')) throw Error('mixed mismatch');
  choose('after',['<broken>']);
  await get('compare').onclick();
  if(counts() || !get('error').textContent) throw Error('invalid report');
  document.body.dataset.verified = 'yes';
})();
</script>"""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "check.html"
            path.write_text(page.replace("</html>", check + "</html>"), encoding="utf-8")
            result = subprocess.run(["google-chrome", "--headless", "--disable-gpu",
                                     "--user-data-dir=" + str(Path(folder) / "profile"),
                                     "--virtual-time-budget=5000", "--dump-dom", path.as_uri()],
                                    capture_output=True, timeout=30, check=True)
            self.assertTrue(b'data-verified="yes"' in result.stdout,
                            "Browser did not complete the sample, mixed and invalid input checks")
