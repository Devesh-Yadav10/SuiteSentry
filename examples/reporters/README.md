# Compare JUnit reports from six test runners

The first five pairs start with three executed identities. The second run removes
one and skips another. The PHPUnit pair keeps one data set and removes another.
From the SuiteSentry repository root, try these independently.

```bash
python suitesentry.py examples/reporters/vitest/{before,after}.xml --json
python suitesentry.py examples/reporters/playwright/{before,after}.xml --json
python suitesentry.py examples/reporters/gradle/{before,after} --json
python suitesentry.py examples/reporters/go/{before,after}.xml --json
python suitesentry.py examples/reporters/dotnet/{before,after}.xml --json
python suitesentry.py examples/reporters/phpunit/{before,after}.xml --json
```

Each command exits 1 for test loss. Add `--report-only` to inspect without failing.
Run `python -m unittest test_reporters` to check the exact identities and status
without installing any of these tools. The first five examples come from synthetic
runs with timings, host information, logs, properties and free text removed. The
PHPUnit pair is hand-authored, as described below.

## Regenerate reports

Use a fresh empty directory per recipe with Bash and GNU sed. Keep the same
working directory across each pair. Compare the two generated files with
`suitesentry before.xml after.xml --json` (use directories for Gradle).
Run only the producer commands under `set -e` so a failed test stops the recipe.

### Vitest 3.2.6 on Node 24

The file path supplies the classname. Moving the file changes the identity.

```bash
set -e
npm install --save-dev vitest@3.2.6
cat >sample.test.mjs <<'JS'
import {test} from 'vitest'
test('keep', () => {})
if (!process.env.AFTER) test('remove', () => {})
test.skipIf(!!process.env.AFTER)('pause', () => {})
JS
unset AFTER
npx vitest run sample.test.mjs --reporter=junit --outputFile=before.xml
AFTER=1 npx vitest run sample.test.mjs --reporter=junit --outputFile=after.xml
```

### Playwright Test 1.56.1 on Node 24

These tests use no browser fixtures. With the default JUnit settings, both
`--repeat-each=2` and two named projects running the same tests produced six
testcase elements but only three distinct file/title pairs. A surviving copy
can hide a loss. Compare each project's reports separately across builds.

```bash
set -e
npm install --save-dev @playwright/test@1.56.1
cat >a.spec.js <<'JS'
const {test} = require('@playwright/test')
test('keep', async () => {})
if (!process.env.AFTER) test('remove', async () => {})
JS
cat >b.spec.js <<'JS'
const {test} = require('@playwright/test')
test('pause', async () => { test.skip(!!process.env.AFTER) })
JS
unset AFTER
PLAYWRIGHT_JUNIT_OUTPUT_NAME=before.xml npx playwright test --reporter=junit
AFTER=1 PLAYWRIGHT_JUNIT_OUTPUT_NAME=after.xml npx playwright test --reporter=junit
```

### Gradle 8.12 with Corretto 21.0.13 and JUnit 4.13.2

Gradle writes one XML file per class under `build/test-results/test`.
Both classes define `keep`. Only `BTest.keep` becomes skipped. Copy the XML
before rebuilding so the second run cannot replace the first.
This offline sample uses the JUnit jars bundled with this specific distribution.

```bash
set -e
mkdir -p src/test/java before after
echo "rootProject.name='sample'" >settings.gradle
cat >build.gradle <<'GRADLE'
plugins { id 'java' }
dependencies {
    testImplementation files(
        gradle.gradleHomeDir.toString() + '/lib/junit-4.13.2.jar',
        gradle.gradleHomeDir.toString() + '/lib/hamcrest-core-1.3.jar')
}
GRADLE
echo 'public class ATest { @org.junit.Test public void keep() {} @org.junit.Test public void remove() {} }' >src/test/java/ATest.java
echo 'public class BTest { @org.junit.Test public void keep() {} }' >src/test/java/BTest.java
gradle --offline test
cp build/test-results/test/*.xml before/
sed -i 's/ @org.junit.Test public void remove() {}//' src/test/java/ATest.java
sed -i 's/@org.junit.Test/@org.junit.Ignore @org.junit.Test/' src/test/java/BTest.java
gradle --offline test
cp build/test-results/test/*.xml after/
```

### Go 1.23.6 with go-junit-report v2.1.0

The exporter uses the full package path as classname, so both `TestKeep`
methods remain distinct. Disable caching and use `pipefail` to preserve
a failing Go command even if the converter successfully writes XML.

```bash
set -eo pipefail
GOBIN="$PWD/bin" go install github.com/jstemmer/go-junit-report/v2@v2.1.0
go mod init example.org/demo
mkdir a b
for p in a b; do
  echo "package $p
import \"testing\"
func TestKeep(t *testing.T) {}" >"$p/sample_test.go"
done
echo 'func TestRemove(t *testing.T) {}' >>a/sample_test.go
go test -count=1 -v ./... 2>&1 | bin/go-junit-report -set-exit-code >before.xml
sed -i '/TestRemove/d' a/sample_test.go
sed -i 's/{}/{ t.Skip("paused") }/' b/sample_test.go
go test -count=1 -v ./... 2>&1 | bin/go-junit-report -set-exit-code >after.xml
```

### .NET SDK 8.0.408 with xUnit and JunitXml.TestLogger 4.0.254

Use the JUnit logger because SuiteSentry expects testcase elements and TRX
uses a different schema. Keep a namespace on the test class. In a trial
without one, this logger emitted `UnknownNamespace.UnknownType` and included
the class in the test name. Changing naming settings between runs can
therefore look like a removal.

```bash
set -e
cat >Sample.csproj <<'XML'
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup><TargetFramework>net8.0</TargetFramework></PropertyGroup>
  <ItemGroup>
    <PackageReference Include="Microsoft.NET.Test.Sdk" Version="17.12.0" />
    <PackageReference Include="xunit" Version="2.9.2" />
    <PackageReference Include="xunit.runner.visualstudio" Version="2.8.2" />
    <PackageReference Include="JunitXml.TestLogger" Version="4.0.254" />
  </ItemGroup>
</Project>
XML
cat >Smoke.cs <<'CS'
namespace Demo;
public class Smoke {
    [Xunit.Fact] public void Keep() {}
    [Xunit.Fact] public void Remove() {}
    [Xunit.Fact] public void Pause() {}
}
CS
dotnet test --logger "junit;LogFilePath=$PWD/before.xml"
sed -i '/Remove/d;s/Fact\] public void Pause/Fact(Skip="paused")] public void Pause/' Smoke.cs
dotnet test --logger "junit;LogFilePath=$PWD/after.xml"
```

### PHPUnit 12

PHPUnit's [JUnit export option](https://docs.phpunit.de/en/12.5/cli-options.html#logging)
writes a report to a file. With PHPUnit installed in a PHP project, run the
following command before and after removing a data set from a test's
[data provider](https://docs.phpunit.de/en/12.5/writing-tests-for-phpunit.html#data-providers):

```bash
vendor/bin/phpunit --log-junit before.xml
# Remove one named data set without changing the other one's name.
vendor/bin/phpunit --log-junit after.xml
```

The bundled pair is hand-authored synthetic XML, modeled on the nested suite
structure and named data sets in the [PHPUnit 12 JUnit report example](https://github.com/sebastianbergmann/phpunit/issues/6162).
It omits timings, file paths and other incidental metadata; it is not a captured
PHPUnit run. The full name `testTotal with data set "discount cart"` under
`Demo.CartTest` is missing from the second report, while
`testTotal with data set "standard cart"` still runs. SuiteSentry exits 1.
PHP and PHPUnit are not needed to compare the checked-in XML.
