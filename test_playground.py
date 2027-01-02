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
  function choose(id, data) {
    const transfer = new DataTransfer();
    for(const xml of data) transfer.items.add(new File([xml], 'report.xml'));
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
            self.assertIn(b'data-verified="yes"', result.stdout)
