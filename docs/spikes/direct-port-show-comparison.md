| Group | Scenario | Django 1.1 (2009) | Django 5.2 port | Result |
|---|---|---|---|---|
| HTTP | GET existing report | `200` | `200` | **same** |
| HTTP | GET unknown id | `404` | `404` | **same** |
| HTTP | GET without trailing slash | `301 /crime/show/1/` | `301 /crime/show/1/` | **same** |
| HTTP | GET with extra prefix (unanchored regex) | `200` | `404` | **DIFF** |
| HTTP | HEAD existing report | `302 /crime/show/1/` | `302 /crime/show/1/` | **same** |
| HTTP | POST to show (no token) | `302 /crime/show/1/` | `403` | **DIFF** |
| Page | title | `Terrible Crime \| www.malaysiacrime.com` | `Terrible Crime \| www.malaysiacrime.com` | **same** |
| Page | headline | `Terrible Crime` | `Terrible Crime` | **same** |
| Page | subline | `17 years, 7 months ago at Ipoh, Perak on 30 Mar 2009 reported by Nizar` | `17 years, 7 months ago at Ipoh, Perak on 30 Mar 2009 reported by Nizar` | **same** |
| Page | details html | `<p>Stealing of power by force.</p>` | `<p>Stealing of power by force.</p>` | **same** |
| Page | update link | `/crime/update/1/` | `/crime/update/1/` | **same** |
| Page | map point | `3.1, 101.1` | `3.1, 101.1` | **same** |
| Page | map zoom | `13` | `13` | **same** |
| Page | stylesheet href | `/static/stylesheets/base.css` | `/static/stylesheets/base.css` | **same** |
| Page | comment form action | `/comments/post/` | `/comments/post/` | **same** |
| Page | comment form fields | `comment content_type email honeypot name object_pk post preview security_hash timestamp url` | `comment content_type email honeypot name object_pk post preview security_hash timestamp url` | **same** |
| Page | csrf token in form | `False` | `True` | **DIFF** |
| Page | comment count line | (none) | (none) | **same** |
| Page | comments html | (none) | (none) | **same** |
| Comments | preview status | `200` | `200` | **same** |
| Comments | preview renders markdown | `True` | `True` | **same** |
| Comments | post status | `302 /comments/posted/` | `302 /comments/posted/` | **same** |
| Comments | posted page status | `200` | `200` | **same** |
| Comments | posted page back link | `/crime/show/1/` | `/crime/show/1/` | **same** |
| Comments | show page comment count | `// 1 comment` | `// 1 comment` | **same** |
| Comments | show page comment html | `<span>written about <strong>0 minutes</strong> ago by <strong>Commenter</strong>:</span><br /> <p><em>italic</em> comment</p>` | `<span>written about <strong>0 minutes</strong> ago by <strong>Commenter</strong>:</span><br /> <p><em>italic</em> comment</p>` | **DIFF** |
| Markdown formatting | _italic_ | `<p><em>italic</em></p>` | `<p><em>italic</em></p>` | **same** |
| Markdown formatting | __bold__ | `<p><strong>bold</strong></p>` | `<p><strong>bold</strong></p>` | **same** |
| Markdown formatting | ![picture name](http://example.com/pic.jpg) | `<p><img alt="picture name" src="http://example.com/pic.jpg" /></p>` | `<p><img alt="picture name" src="http://example.com/pic.jpg"></p>` | **DIFF** |
| Markdown formatting | [link name](http://example.com/link.html) | `<p><a href="http://example.com/link.html">link name</a></p>` | `<p><a href="http://example.com/link.html">link name</a></p>` | **same** |
| Markdown formatting | line one\nline two | `<p>line one line two</p>` | `<p>line one line two</p>` | **same** |
| Markdown formatting | * one\n* two | `<ul> <li>one</li> <li>two</li> </ul>` | `<ul> <li>one</li> <li>two</li> </ul>` | **same** |
| Markdown formatting | # Heading | `<h1>Heading</h1>` | `<h1>Heading</h1>` | **same** |
| Markdown formatting | a < b & c | `<p>a &lt; b &amp; c</p>` | `<p>a &lt; b &amp; c</p>` | **same** |
| Markdown XSS corpus | <script>alert(1)</script> | `<p>[HTML_REMOVED]</p>` | `<p>[HTML_REMOVED]</p>` | **same** |
| Markdown XSS corpus | <img src=x onerror=alert(1)> | `<p>[HTML_REMOVED]</p>` | `<p>[HTML_REMOVED]</p>` | **same** |
| Markdown XSS corpus | <svg onload=alert(1)> | `<p>[HTML_REMOVED]</p>` | `<p>[HTML_REMOVED]</p>` | **same** |
| Markdown XSS corpus | <iframe src="https://evil.example/"></iframe> | `<p>[HTML_REMOVED]</p>` | `<p>[HTML_REMOVED]</p>` | **same** |
| Markdown XSS corpus | <a href="javascript:alert(1)">x</a> | `<p>[HTML_REMOVED]x[HTML_REMOVED]</p>` | `<p>[HTML_REMOVED]x[HTML_REMOVED]</p>` | **same** |
| Markdown XSS corpus | [x](javascript:alert(1)) | `<p><a href="">x</a></p>` | `<p><a>x</a></p>` | **DIFF** |
| Markdown XSS corpus | [x](JaVaScRiPt:alert(1)) | `<p><a href="">x</a></p>` | `<p><a>x</a></p>` | **DIFF** |
| Markdown XSS corpus | [x](  javascript:alert(1)) | `<p><a href="">x</a></p>` | `<p><a>x</a></p>` | **DIFF** |
| Markdown XSS corpus | [x](&#106;avascript:alert(1)) | `<p><a href="">x</a></p>` | `<p><a>x</a></p>` | **DIFF** |
| Markdown XSS corpus | [x](java&#x09;script:alert(1)) | `<p><a href="">x</a></p>` | `<p><a>x</a></p>` | **DIFF** |
| Markdown XSS corpus | ![x](javascript:alert(1)) | `<p><img alt="x" src="" />)</p>` | `<p><img alt="x"></p>` | **DIFF** |
| Markdown XSS corpus | [x](data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==) | `<p><a href="">x</a></p>` | `<p><a>x</a></p>` | **DIFF** |
| Markdown XSS corpus | [x][1]\n\n[1]: javascript:alert(1) | `<p><a href="">x</a></p>` | `<p><a>x</a></p>` | **DIFF** |
| Markdown XSS corpus | <javascript:alert(1)> | `<p>[HTML_REMOVED]</p>` | `<p>[HTML_REMOVED]</p>` | **same** |
| Markdown XSS corpus | [x](http://a.example/" onmouseover="alert(1)) | `<p><a href="http://a.example/&quot; onmouseover=&quot;alert(1)">x</a></p>` | `<p><a href="http://a.example/&quot; onmouseover=&quot;alert(1">x</a>)</p>` | **DIFF** |
| Markdown XSS corpus | ![x](http://a.example/x.png" onerror="alert(1)) | `<p><img alt="x" src="http://a.example/x.png&quot;" title="onerror=&quot;alert(1" />)</p>` | `<p><img alt="x" src="http://a.example/x.png&quot; onerror=&quot;alert(1">)</p>` | **DIFF** |
| Markdown XSS corpus | payloads with active content (static check) | `0 of 16` | `0 of 16` | **same** |

36 of 51 scenarios the same.
