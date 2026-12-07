# pinyin4j

A Maven project converted from SourceForge pinyin4j 2.5.0. It converts Simplified and Traditional Chinese characters into Hanyu Pinyin and several other romanization systems, with support for multiple pronunciations and customizable output formats. An update script is included to convert the latest Unihan data from www.unicode.org into the pinyin dictionary.

## Requirements

- JDK 8 or later
- Maven 3.x
- Source encoding: UTF-8
- Python 3.x

## Dependency

```xml
<dependency>
    <groupId>com.github.iriya</groupId>
    <artifactId>pinyin4j</artifactId>
    <version>2.5.0</version>
</dependency>
```

## Usage

```java
import com.github.iriya.pinyin4j.PinyinHelper;
import com.github.iriya.pinyin4j.format.HanyuPinyinCaseType;
import com.github.iriya.pinyin4j.format.HanyuPinyinOutputFormat;
import com.github.iriya.pinyin4j.format.HanyuPinyinToneType;
import com.github.iriya.pinyin4j.format.HanyuPinyinVCharType;

HanyuPinyinOutputFormat format = new HanyuPinyinOutputFormat();
format.setCaseType(HanyuPinyinCaseType.LOWERCASE);
format.setToneType(HanyuPinyinToneType.WITH_TONE_NUMBER);
format.setVCharType(HanyuPinyinVCharType.WITH_U_UNICODE);

String[] pinyin = PinyinHelper.toHanyuPinyinStringArray('汉', format);
// pinyin[0] = "han4"
```

`PinyinHelper` also provides `toTongyongPinyinStringArray`, `toWadeGilesPinyinStringArray`, `toMPS2PinyinStringArray`, `toYalePinyinStringArray`, and `toGwoyeuRomatzyhStringArray`.

## Build and Test

```bash
mvn clean test    # Compile and run the JUnit 5 tests
mvn clean package # Build the jar
```

## Project Structure

```
pom.xml
LICENSE
README.md
scripts/
  update_pinyin_db.py                         # Unihan dictionary update script
src/
  main/
    java/
      com/github/iriya/pinyin4j/              # Main pinyin4j source code
        format
        format/exception/
      com/hp/hpl/sparta/                      # Bundled XML/XPath parser implementation
    resources/
      pinyindb/
        unicode_to_hanyu_pinyin.txt           # Unicode to Hanyu Pinyin mapping
        pinyin_mapping.xml
        pinyin_gwoyeu_mapping.xml
  test/
    java/
      com/github/iriya/pinyin4j/PinyinHelperTest.java
```

## Updating the Pinyin Dictionary

`scripts/update_pinyin_db.py` uses only the Python 3 standard library; no extra packages are required.

```bash
python scripts/update_pinyin_db.py            # Download and apply the latest Unihan data
python scripts/update_pinyin_db.py --dry-run  # Preview changes without modifying files
python scripts/update_pinyin_db.py --force    # Force regeneration, ignoring the saved version
python scripts/update_pinyin_db.py --readings path/to/Unihan_Readings.txt --dry-run
```

The script works as follows:

1. Download `Unihan.zip` and extract `Unihan_Readings.txt`.
2. Read the `Date` and `Unicode Version` from the file header and compare them with the saved record in `scripts/.cache/unihan_readings_meta.txt`. Continue when there is no record, a newer date, or a different version.
3. Convert the modern Mandarin fields `kMandarin`, `kXHC1983`, and `kTGHZ2013` into the `unicode_to_hanyu_pinyin.txt` format, add special entries that Unihan does not cover (such as `3007 (ling2)`), and generate a new dictionary that replaces the existing file. Historical readings from `kHanyuPinyin` are excluded.
4. Back up the original dictionary as `unicode_to_hanyu_pinyin.txt.bak.{timestamp}` before updating it.

Downloaded files are cached in `scripts/.cache/`. Both the cache and backup files are excluded by `.gitignore`.

## Publishing to Maven Central

Releases are published by GitHub Actions when a version tag such as `v2.5.0` is pushed. The tag must match the `<version>` in `pom.xml`, and the version must not already exist on Maven Central.

Before the first release, complete these one-time steps:

1. Sign in to [Sonatype Central Portal](https://central.sonatype.com/) and verify the `com.github.iriya` namespace against the GitHub account `iriya`.
2. Generate a Central Portal token; note its username and token/password.
3. Generate a GPG key, export the ASCII-armored private key, note its passphrase, and publish the public key to a public keyserver.
4. Add these secrets to the GitHub repository under Settings → Secrets and variables → Actions:
   - `CENTRAL_USERNAME`
   - `CENTRAL_TOKEN`
   - `GPG_PRIVATE_KEY`
   - `GPG_PASSPHRASE`

To release:

```bash
git tag v2.5.0
git push origin v2.5.0
```

The workflow validates the tag, checks that the version is not already published, builds the jar plus sources and javadoc jars, signs the artifacts with GPG, and uploads them through the Central Portal. First-time publications may require manual confirmation in Central Portal before the artifacts appear on Maven Central.

The published jar contains `META-INF/LICENSE`, `META-INF/NOTICE`, and `META-INF/LGPL.txt`.

## License

The pinyin4j source is licensed under GPL v2 or later (this distribution uses GPL v3, see `LICENSE`). The bundled `com.hp.hpl.sparta` library remains under LGPL v2.1 or later, and the dictionary data is derived from the Unicode Unihan Database. See `NOTICE` for attribution and details.
