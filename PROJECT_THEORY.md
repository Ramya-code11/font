# Tamil Handwriting Font Pipeline: Architectural & Theoretical Guide

This document provides a comprehensive theoretical and architectural explanation of the Tamil Handwriting Font Pipeline. It serves as the definitive reference for the design decisions, mathematical and coordinate transformations, digital typography mechanisms, and algorithmic pipelines implemented across the backend and frontend systems.

---

## 1. Introduction to the Tamil Script & Shaping Challenges

The Tamil script is a Brahmic family script containing **247 characters** in its traditional composition:
*   **12 Pure Vowels (*Uyir*):** அ, ஆ, இ, ஈ, உ, ஊ, எ, ஏ, ஐ, ஒ, ஓ, ஔ
*   **1 Aytham (Special character):** ஃ
*   **18 Pure Consonants (*Mei*):** Dotted letters (e.g., க், ங், ச்)
*   **216 Combined Consonant-Vowels (*Uyirmei*):** Formed by marrying a base consonant (e.g., க) with a vowel sign.

### The Complexity of Digital Shaping
Unlike the Latin script, where characters are printed sequentially from left to right, Tamil characters require complex spatial reordering and composition. The positioning of vowel signs varies drastically relative to the base consonant:
1.  **Right-Side Marks:** Characters like *aa* (ா) or *au* (ள) appear to the right of the consonant (e.g., கா, கௌ).
2.  **Left-Side Marks:** Vowels like *e* (ெ), *ee* (ே), and *ai* (ை) must be rendered to the *left* of the consonant (e.g., கெ, கே, கை), despite being typed *after* the consonant in the logical character sequence.
3.  **Surrounding (Split) Marks:** Vowels like *o* (ொ) and *oo* (ோ) surround the consonant on both sides (e.g., கொ, கோ).

To render these correctly, a digital system cannot simply output sequential character blocks. It must rely on a **Shaping Engine** (such as HarfBuzz, Uniscribe, or DirectWrite) that interprets OpenType Glyph Substitution (**GSUB**) rules to swap out individual characters for composed glyph ligatures dynamically.

---

## 2. Complete System Architecture

The pipeline is split into a modern decoupled stack:

```mermaid
graph TD
    A[Next.js Frontend] -->|1. Requests Template| B(FastAPI Backend)
    B -->|2. Renders Grid & Labels| A
    A -->|3. Uploads Handwriting Template PNG| B
    B -->|4. Image Preprocessing & Contour Extraction| C[OpenCV Processing Engine]
    C -->|5. Coordinate Transformation & Winding Reversal| D[SVG Path Generator]
    D -->|6. Compile SVG Font defs| E[fontTools FontBuilder]
    E -->|7. Inject OpenType GSUB Tables & OS/2 Metadata| F[TrueType Font File .ttf]
    F -->|8. Save to DB| G[MongoDB Store]
    F -->|9. Serve to Client| A
```

1.  **Frontend (Next.js):** Provides a visual dashboard to request templates, preview glyph forms, trigger compilation, and download the compiled TrueType Font.
2.  **Backend (FastAPI):** A high-performance Python engine responsible for grid drawing, image crop segmentation, contour extraction, SVG path building, OpenType table compiling, and database synchronization.
3.  **Database (MongoDB):** Acts as a persistent store, saving completed `.ttf` files as binary arrays (`BSON Binary`) mapped to user accounts.

---

## 3. Digital Font Geometry: Quadratic vs. Cubic Curves

When converting hand-drawn contours into scalable font vectors, the system must conform to specific geometric outline standards.

```
PostScript / OpenType (C2):            TrueType (C1):
      Cubic Bézier                          Quadratic Bézier
   P1 (Control Point)                      P1 (Control Point)
     o-----------o P2 (Control)                o
    /             \                           / \
   /               \                         /   \
  /                 \                       /     \
 o-------------------o                     o-------o
P0 (Start)          P3 (End)              P0       P2 (End)
```

Digital typography utilizes two primary parametric curve formats:
*   **Cubic Bézier Curves (PostScript/C2 Outlines):** Defined by a start point $P_0$, an end point $P_3$, and two independent control points $P_1$ and $P_2$. 
    $$B(t) = (1-t)^3 P_0 + 3(1-t)^2 t P_1 + 3(1-t) t^2 P_2 + t^3 P_3, \quad t \in [0, 1]$$
*   **Quadratic Bézier Curves (TrueType/C1 Outlines):** Defined by a start point $P_0$, an end point $P_2$, and a single shared control point $P_1$.
    $$B(t) = (1-t)^2 P_0 + 2(1-t) t P_1 + t^2 P_2, \quad t \in [0, 1]$$

### The Vector Choice of this Pipeline
Our pipeline compiles into **TrueType (.ttf) format**, which relies strictly on **quadratic Bézier outlines** (internally represented by the `glyf` table).
When coordinates are captured via OpenCV, they are initially translated into polygons (highly dense linear segments `M` and `L`). 
1.  **Direct Linear Approximations:** Capturing contour coordinate lists directly and converting them into dense linear point maps avoids the computational overhead of curve fitting, resulting in an organic, highly authentic "handwritten" look.
2.  **Pen-Stroke Accuracy:** Keeping nodes close together prevents smoothing engines from rounding out unique personal handwriting idiosyncrasies.

---

## 4. Mathematical Modeling of the Grid Template

The sheet grid where the user writes must be generated deterministically so that the crop engine knows exactly where to segment each letter.

```
|<----------------------- Image Width: 1000px ------------------------>|
 50px     100px    50px    100px    50px
+------+ +-------+ +----+ +-------+ +----+
| Cell | | Space | |    | |       | |    | ...
| (1)  | |       | |    | |       | |    |
+------+ +-------+ +----+ +-------+ +----+
```

### The Grid Coordinate Equations
Let the grid system be defined by:
*   $W_{image} = 1000\text{ px}$ (Nominal standardized width)
*   $W_{box} = 100\text{ px}$ (Width of each writing box)
*   $H_{box} = 100\text{ px}$ (Height of each writing box)
*   $S_x = 50\text{ px}$ (Horizontal gap between boxes)
*   $S_y = 100\text{ px}$ (Vertical gap between boxes, providing $50\text{ px}$ space above for the label and $50\text{ px}$ spacing overall)
*   $X_{start} = 50\text{ px}$ (Initial margin from the left boundary)
*   $Y_{start} = 50\text{ px}$ (Initial margin from the top boundary)
*   $N_{cols} = 6$ (Number of columns per grid row)

The top-left coordinates $(X_n, Y_n)$ of the $n$-th box (0-indexed, where $n \in [0, N-1]$) are calculated using the division and modulo operators:

$$\text{Col}(n) = n \pmod{N_{cols}}$$
$$\text{Row}(n) = \lfloor n / N_{cols} \rfloor$$

Using these row and column offsets, the coordinates of the bounding box are defined by:

$$X_{start}(n) = X_{start} + \text{Col}(n) \times (W_{box} + S_x)$$
$$Y_{start}(n) = Y_{start} + \text{Row}(n) \times (H_{box} + S_y)$$
$$X_{end}(n) = X_{start}(n) + W_{box}$$
$$Y_{end}(n) = Y_{start}(n) + H_{box}$$

### Bounding Rectangles Table
For the first few boxes in a row, the mathematics yield:
*   **Box 0 (Col 0, Row 0):** $X \in [50, 150]$, $Y \in [50, 150]$
*   **Box 1 (Col 1, Row 0):** $X \in [200, 300]$, $Y \in [50, 150]$
*   **Box 5 (Col 5, Row 0):** $X \in [800, 900]$, $Y \in [50, 150]$
*   **Box 6 (Col 0, Row 1):** $X \in [50, 150]$, $Y \in [200, 300]$ (since $S_y$ incorporates vertical positioning)

---

## 5. Algorithmic Pipeline & Theoretical Mechanics

The complete lifecycle of transforming pen-and-paper handwriting into a production-ready desktop font is carried out across several distinct phases.

```
[Filled Template] ──> [Grayscale & Threshold] ──> [Cell Segmentation] ──> [Contour Detection]
                                                                                │
[TTF Font Output] <── [GSUB & OS/2 Compilation] <── [SVG Path Gen] <── [Winding Reversal & Scale]
```

---

### Phase 1: Template Generation & Normalization

To capture a user's handwriting, the backend generates an alignment-grid sheet containing reference labels.
*   **Font Choice for Labels:** The backend prioritizes `latha.ttf` or `Nirmala.ttc` over generic fallback fonts. These fonts natively support Tamil complex rendering under Python's Pillow (`PIL.ImageFont`) library.
*   **Unicode Normalization:** All labels undergo **Unicode Normalization Form C (NFC)**. This ensures that split vowels (such as ொ) are kept as precomposed characters instead of separate codepoints, ensuring correct label positioning.
*   **Grid Color Isolation:** Grid boundaries are drawn using light grey (`#e0e0e0`) and index numbering is rendered in a soft mid-grey (`#aaaaaa`). These precise shades are chosen so that standard thresholding algorithms can completely erase the grid framework, leaving only the dark pen strokes.

---

### Phase 2: Computer Vision & Contour Extraction

Upon receiving the scanned template, the backend standardizes the resolution and executes segmentation:

1.  **Adaptive Resizing:** The image width is locked to `1000px` to maintain fixed horizontal coordinates, and the height scales proportionally.
2.  **Cell Segmentation:** Coordinates are calculated matching the template's grid layout. To prevent boundary bleeding and ignore surrounding label text, an inner margin (padding) of `8px` is applied to crop regions:
    $$\text{Crop Box} = [X_{start} + 8, Y_{start} + 8, X_{end} - 8, Y_{end} - 8]$$
3.  **Binarization (Thresholding):** The cropped color slice is converted to grayscale and processed through a threshold:
    ```python
    _, thresh = cv2.threshold(cv_img, 140, 255, cv2.THRESH_BINARY_INV)
    ```
    A cutoff index of `140` safely eliminates the `#aaaaaa` label text and grid artifacts while preserving fine, low-contrast pen strokes (such as dots).
4.  **Structural Erasure:** A safety zone is cleared on the crop to completely eliminate numbering remnants:
    *   Outer border pixels are hard-cleared to `0`.
    *   The top-left corner (first 22% of height, 42% of width) is hard-cleared to ignore the reference numbers printed inside the boxes.
5.  **Contour Detection:** Active glyph contours are identified using the `cv2.findContours` algorithm with the `CHAIN_APPROX_TC89_KCOS` approximation.
    *   **Noise Filtering:** Contours with a total area smaller than $15\text{ px}^2$ are skipped. This preserves legitimate details (such as the three distinct dots in ஃ) while removing micro-noise.
    *   **Artifact Removal:** Structural boxes accidentally drawn with dark ink are filtered using their bounding rectangle's *extent ratio* (ratio of contour area to bounding box area). If the extent exceeds $0.85$ and the box is large, it is classified as a grid block and discarded.

#### Teh-Chin Dominant Point Detection Algorithm (`CHAIN_APPROX_TC89_KCOS`)
OpenCV identifies dominant points on the digital contours using the Teh-Chin chain approximation algorithm (1989). 
This algorithm evaluates a **$k$-cosine curvature metric** at each index $i$ of a digital curve sequence to detect corners dynamically:
$$\cos \theta_k(i) = \frac{\mathbf{a}_i \cdot \mathbf{b}_i}{\|\mathbf{a}_i\| \|\mathbf{b}_i\|}$$
where:
$$\mathbf{a}_i = P_{i-k} - P_i \quad \text{and} \quad \mathbf{b}_i = P_{i+k} - P_i$$
*   **Curvature Evaluation:** The parameter $k$ represents a local window length that varies dynamically based on the curve length and line geometry.
*   **Peak Curvature Identification:** Point $P_i$ is classified as a dominant (key) point if the angle $\theta_k(i)$ reaches a local minimum (signaling maximum bending or a corner, where the cosine value reaches a minimum).
*   **Polygon Simplification:** Points that fall on flat segments (where curvature $\theta_k(i) \approx 180^\circ$ and $\cos \theta_k(i) \approx -1$) are discarded. This significantly optimizes vector output size while maintaining sharp corners and high structural fidelity.

---

### Phase 3: Coordinate Transformations & Mathematical Inversions

Raster images place the origin $(0,0)$ at the **top-left** corner, with $Y$ increasing downwards. Digital fonts (TrueType) use a vector grid system (Units per Em - UPM) where the origin $(0,0)$ sits on the **baseline**, with $Y$ increasing upwards.

To bridge this gap, three consecutive mathematical conversions are performed:

```
 Raster (Top-Left 0,0)  ──>  Normalize & Scale  ──>  Invert Y (Baseline-Upwards 0,0)
     Y increases down            Scale to UPM               Y increases up
```

1.  **Uniform Scaling:**
    The raster dimensions $W \times H$ are scaled to fit a standard UPM square ($1000 \times 1000$):
    $$x_{scaled} = x_{raw} \times \left(\frac{1000}{W}\right)$$
    $$y_{scaled} = y_{raw} \times \left(\frac{1000}{H}\right)$$
2.  **Y-Axis Inversion:**
    The $Y$ coordinate is inverted so that the baseline remains correct:
    $$y_{vector} = 1000 - y_{scaled}$$
3.  **Contour Winding Order Reversal:**
    TrueType outlines rely on the **Non-Zero Winding Rule** to distinguish solid vector strokes from hollow spaces (e.g., the center holes of letters like 'ர' or 'ம').

#### Mathematical Foundations of the Non-Zero Winding Rule
For any point $P(x_p, y_p)$ in a 2D plane, its winding number $w(P, C)$ with respect to a closed parameteric curve $C$ is calculated via the line integral:
$$w(P, C) = \frac{1}{2\pi} \oint_C \frac{(x - x_p) dy - (y - y_p) dx}{(x - x_p)^2 + (y - y_p)^2}$$
In discrete polygonal meshes, this is evaluated by casting an arbitrary ray $R$ starting from $P$ to infinity. The winding number is calculated based on edge crossings:

```
                  Ray R ---> (to infinity)
                   |
       Edge 1 (CW) | Upwards Crossing (+1)
   o-------------> X -------------> o
                   |
       Edge 2 (CCW)| Downwards Crossing (-1)
   o <------------- X <------------- o
                   |
```

*   **Upwards Crossings:** Polygon edges crossing the ray upwards (increasing Y) add $+1$ to the winding number.
*   **Downwards Crossings:** Polygon edges crossing the ray downwards (decreasing Y) subtract $-1$ from the winding number.
*   **Fill Rule:** If $w(P, C) \neq 0$, the point is classified as **inside** (rendered solid). If $w(P, C) = 0$, the point is classified as **outside** (rendered as a transparent hole).

#### Why Winding Order Reversals are Mandatory
TrueType rasterizers require **Clockwise (CW)** point arrays for solid fills and **Counter-Clockwise (CCW)** point arrays for interior transparent holes.

Because standard image raster coordinates put $(0,0)$ in the top-left corner, Y-inversion ($1000 - y$) reflects the grid over the horizontal axis. This reflection mathematically flips the orientation (changing the sign of the cross-product $\mathbf{u} \times \mathbf{v}$). Consequently:
*   A solid CW contour is mirrored into a CCW contour.
*   The system would interpret the solid outer boundary as a subtractive hole, resulting in rendering failure (blank characters).

To counteract this geometric flip, the backend reverses the point sequence array in memory before generating the final path:
```python
pts = pts[::-1]  # Restores CW orientation for solid fills
```

---

## 6. Advanced Perspective Correction Theory (Homography)

When users scan or take photographs of their handwriting sheets using mobile phones, the templates are frequently warped due to three common physical distortions:

```
Rotational Skew:             Perspective Warp:             Radial Lens Distortion:
    +--------+                  +----------+                  +---+---+
   /        /                  /          /                  /   |   \
  /        /                  /          /                  |    |    |
 +--------+                  +----------+                    \   |   /
                             /            \                   +---+---+
```

To make the static coordinate grid cropping resilient to these optical issues, we must establish a **Perspective Correction System** based on **Homography Matrices**.

### The Homography Matrix Equation
A perspective transformation maps points from the source image plane $(x, y)$ to the rectified target template grid plane $(x', y')$. This projective mapping is represented by a $3 \times 3$ matrix $H$:

$$\begin{bmatrix} x'_i \\ y'_i \\ 1 \end{bmatrix} \sim H \begin{bmatrix} x_i \\ y_i \\ 1 \end{bmatrix} = \begin{bmatrix} h_{11} & h_{12} & h_{13} \\ h_{21} & h_{22} & h_{23} \\ h_{31} & h_{32} & 1 \end{bmatrix} \begin{bmatrix} x_i & y_i & 1 \end{bmatrix}^T$$

This yields the explicit transformation coordinates:

$$x'_i = \frac{h_{11}x_i + h_{12}y_i + h_{13}}{h_{31}x_i + h_{32}y_i + 1}$$
$$y'_i = \frac{h_{21}x_i + h_{22}y_i + h_{23}}{h_{31}x_i + h_{32}y_i + 1}$$

### Calculating and Warping
To solve for the 8 degrees of freedom in $H$, the engine requires at least 4 source points $(x_i, y_i)$ matched to 4 destination points $(x'_i, y'_i)$ representing the absolute corners of the template boundary.
1.  **Corner Detection:** Using marker blocks (like AruCo anchors or solid black square corners) located at the outer margins of the template page.
2.  **Solving $H$:** Calling `cv2.getPerspectiveTransform(src, dst)` calculates the optimal transformation matrix $H$.
3.  **Image Warping:** Executing `cv2.warpPerspective(img, H, (1000, 1000 * aspect_ratio))` applies the matrix map across the entire canvas, returning a perfectly orthographic, aligned, and straight grid sheet.
4.  **Flawless Crops:** Grid cropping calculations can then run reliably, regardless of whether the physical paper was held at an angle or shot with camera tilt.

---

## 7. SVG Font Compilation & Latent Mappings

Before compiling to TrueType, coordinates are written to a master `font.svg` file containing definitions:
*   **Base Mapping:** Direct matching of handwritten characters to their respective Unicode points.
*   **Latin Fallback & Punctuation:** Standard fonts require Latin support to render in operating system previewers (like Windows Font Viewer). The engine includes a Latin Fallback algorithm that maps English alphabetic letters (`a-z`, `A-Z`, `0-9`) to the base handwritten Tamil strokes. This allows users to preview their custom font's texture and styling using English sentences.
*   **Diacritical Mark Synthesis:** Special marks (like pulli `்`, ikar `ி`, ekar `ீ`, ukar `ு`, uukar `ூ`) are mathematically synthesized and pre-calculated inside the SVG definition to ensure standard structural layouts.

---

## 8. TrueType Compilation & OS/2 Table Configuration

Using `fontTools.fontBuilder`, the vector SVG paths are compiled into binary font structures.

#### Glyph Pen Drawing
The engine processes SVG path directives (`M`, `L`, `C`, `Z`) through a regex tokenizer and translates them into explicit `TTGlyphPen` commands:
*   `M x y` $\rightarrow$ `pen.moveTo((x, y))`
*   `L x y` $\rightarrow$ `pen.lineTo((x, y))`
*   `Z` $\rightarrow$ `pen.closePath()`

#### Critical OS/2 Table Tuning
To make Microsoft Word and other system text editors recognize the file as a valid Tamil script font, we configure the **OS/2 and Windows Metrics Table (`OS/2`)**:

```
┌─────────────────────────────────────────────────────────────┐
│                       OS/2 TABLE                           │
├─────────────────────────────────────────────────────────────┤
│ ulUnicodeRange1: 0x00000081 (Basic Latin + Ext)             │
│ ulUnicodeRange3: 0x00000200 (Bit 73 = TAMIL SUPPORT)  <───┐ │
├───────────────────────────────────────────────────────────┼─┤
│ ulCodePageRange1: 0x00020003 (Unicode BMP + Latin 1 & 2)  │ │
└───────────────────────────────────────────────────────────┴─┘
                                                            │
  Without Bit 73 set, Word's complex-script engine          │
  rejects the font and falls back to system defaults. ──────┘
```

1.  **Unicode Range (`ulUnicodeRange`):**
    *   `ulUnicodeRange1` is set to `0x00000081` (Basic Latin + Latin Extended).
    *   `ulUnicodeRange3` is set to `0x00000200` (Enables **Bit 73**: Tamil script range `U+0B80–U+0BFF`).
    
    > [!IMPORTANT]
    > Setting Bit 73 tells the operating system's complex-script rendering system (Uniscribe/DirectWrite) that this font is registered to handle Tamil text. Without this bit, Microsoft Word will skip the font for Tamil and force a fallback (e.g., Latha).
2.  **Code Page Range (`ulCodePageRange`):**
    *   `ulCodePageRange1` is configured to `0x00020003` (Latin 1252 + Latin 1250 + Unicode Basic Multilingual Plane). This permits cross-platform desktop compatibility.
3.  **Digital Signature (DSIG):**
    Windows requires a valid `DSIG` table to prevent font installer warnings. The pipeline injects a dummy `DSIG` table to ensure smooth installation.

---

## 9. OpenType Ligatures & Complex Tamil Shaping

The core of digital Tamil rendering lies in Glyph Substitution (`GSUB`). When typing a composite letter (e.g., *ka* + *e* vowel $\rightarrow$ *ke* / கெ), the input keystrokes are `U+0B95` (க) and `U+0BC6` (ெ). The browser or OS layout engine must reorder and combine these characters dynamically.

The font's OpenType table implements multiple shaping paths using **GDEF** and **GSUB** features:

```
 Keystrokes:  [ க (U+0B95) ]  +  [ ெ (U+0BC6) ]
                     │                 │
                     ▼                 ▼
 Glyph Name:   uni0B95 (Consonant)    uni0BC6 (Vowel Sign)
                     │                 │
                     ├─────────────────┘
                     ▼
 GSUB Rules:  sub uni0BC6 uni0B95 by uni0B95_0BC6; (Reordered Match)
              sub uni0B95 uni0BC6 by uni0B95_0BC6; (Logical Order Match)
                     │
                     ▼
 Rendered:    [ கெ (uni0B95_0BC6) ] (Single Vector Glyph)
```

### GSUB Feature Tables
The pipeline injects four features into the GSUB table:
1.  **`ccmp` (Glyph Composition/Decomposition):** Handles early substitutions.
2.  **`liga` (Standard Ligatures):** Combines standard combinations.
3.  **`pres` (Pre-baselines Presentation):** Handles substitutions *before* the base consonant.
4.  **`psts` (Post-baselines Presentation):** Handles substitutions *after* the base consonant.

### Multi-Engine Compatibility Substitution Strategies
Different layout engines process Tamil text in varying logical orders. To guarantee that the font renders correctly across all platforms, three distinct substitution strategies are compiled simultaneously:

#### 1. Logical Order Substitution
Handles basic environments where input order is preserved directly:
$$\text{Sub } C + V \rightarrow L$$
```text
sub uni0B95 uni0BC6 by uni0B95_0BC6;  # க + ெ -> கெ
```

#### 2. Reordered Substitution
Handles advanced shaping engines (like Uniscribe/HarfBuzz) that automatically shift left-side vowels in front of the consonant before presenting the glyphs to the font's lookup tables:
$$\text{Sub } V + C \rightarrow L$$
```text
sub uni0BC6 uni0B95 by uni0B95_0BC6;  # ெ + க -> கெ
```

#### 3. Decomposed Multi-Part Substitutions
Handles split-vowels like *o* (ொ), *oo* (ோ), and *au* (ௌ). Some layout engines decompose these vowels into separate left and right components (e.g., `ொ` becomes `ெ` and `ா`). The font must match this decomposed state to render the combined ligature correctly:
$$\text{Sub } V_{left} + C + V_{right} \rightarrow L$$
```text
sub uni0BC6 uni0B95 uni0BBE by uni0B95_0BCA;  # ெ + க + ா -> கொ
```

---

### Binary Layout Structure of OpenType GSUB Lookup Type 4 (Ligature Substitution)

Within the compiled `.ttf` binary, GSUB Type 4 substitutions are serialized into explicit structured offset tables to allow direct hardware/OS memory-mapped lookups.

```
+--------------------------------------------------------+
|                 LigatureSubstFormat1                   |
|  - substFormat: 1                                      |
|  - coverageOffset --------------------> CoverageTable  |
|  - ligSetCount: N                                      |
|  - ligatureSetOffsets[N]                               |
+--------------------------|-----------------------------+
                           | (Offset to Set)
                           v
+--------------------------------------------------------+
|                     LigatureSet                        |
|  - ligatureCount: M                                    |
|  - ligatureOffsets[M] ----------------> LigatureTable  |
+--------------------------------------------|-----------+
                                             | (Offset to Ligature)
                                             v
                     +-----------------------------------+
                     |              Ligature             |
                     |  - ligGlyph: Index of Combined    |
                     |  - compCount: C                   |
                     |  - component[C-1] (Remaining Glyphs|
                     +-----------------------------------+
```

#### 1. `LigatureSubstFormat1` Header
Declares the subtable format and maps sequence starting points:
*   **`substFormat` (uint16):** Format identifier (set to `1`).
*   **`coverageOffset` (Offset16):** Byte offset pointing to a `Coverage` table. The Coverage table lists the *first* glyph in the ligature sequence (e.g., `uni0B95` - க). If a character sequence doesn't begin with a glyph in this table, the engine skips this subtable immediately, reducing lookup latency.
*   **`ligSetCount` (uint16):** Number of active `LigatureSet` tables.
*   **`ligatureSetOffsets` (Array of Offset16):** Array of offsets pointing to individual `LigatureSet` tables, ordered by the corresponding glyph indices defined in the Coverage table.

#### 2. `LigatureSet` Subtable
Organizes all potential ligature combinations starting with a specific first glyph:
*   **`ligatureCount` (uint16):** Total number of ligatures in this set.
*   **`ligatureOffsets` (Array of Offset16):** Offsets pointing to `Ligature` tables, sorted by length and alphabetical precedence.

#### 3. `Ligature` Table
Contains the final substitution target and the matching sequence keys:
*   **`ligGlyph` (GlyphID):** Glyph ID of the completed ligature to render (e.g., `uni0B95_0BC6` - கெ).
*   **`compCount` (uint16):** Total number of glyphs in the input sequence, including the first glyph.
*   **`component` (Array of GlyphID):** Array listing the *remaining* glyphs in the sequence (length `compCount - 1`). For example, in a three-glyph replacement rule, the component array lists the second and third Glyphs.

This highly optimized offset index system enables rendering engines (such as HarfBuzz) to evaluate and substitute complex Tamil characters in $O(1)$ or $O(\log N)$ time complexities during text rendering.

---

## 10. Database Schema & Dynamic Font Storage

When fonts are successfully generated and saved by users, the backend stores the compiled data in MongoDB.

### BSON Schema Definition
Each font is stored as a document in the `fonts` collection. The schema structure is defined as follows:

```json
{
  "_id": "ObjectId",
  "author_name": "String",
  "font_name": "String",
  "ttf_file": "BinData (Subtype 0, Binary data payload)",
  "created_at": "ISODate"
}
```

*   **`ttf_file` (Binary Field):** Rather than writing static files to a web server's localized disk—which can cause issues with ephemeral containers or multi-node clusters—the `.ttf` binary is directly converted into raw bytes and wrapped in a MongoDB BSON `Binary` field.
*   **Dynamic Streaming Endpoint:** When a user requests a saved font, the FastAPI backend streams the binary payload directly from MongoDB:
    ```python
    return FileResponse(font_path, media_type="font/ttf")
    ```
    This approach provides a secure, cluster-safe, and scalable architecture.
