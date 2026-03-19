# Question Builder — Tkinter JSON Question Bank Creator

**Exclusively created** for the purpose of expanding questions in the project:

→ https://github.com/tuanx18/multiple_choices_exam_demo_tool  
**A tool for demo any multiple-choices exam/certification. Especially good for training and preparation.**

This single-file Python + Tkinter application helps you quickly and consistently create, edit and organize JSON question blocks in the exact format expected by the **multiple_choices_exam_demo_tool**.

https://github.com/yourusername/question-builder  
*(your fork / mirror repository — replace with actual link)*

## Main Features

- Create new question blocks with:
  - Auto or manual **Question ID**
  - **Category** (free-text entry **or** select from categories already used in the JSON file)
  - Question text (multi-line)
  - Scrollable choices (A, B, C…) with checkboxes to mark correct answer(s)
    - Single correct → `"A"`
    - Multiple correct → `["A", "C"]`
  - Detailed **reasoning** / explanation
  - Difficulty level (1–5)
  - "Can shuffle choices" flag
  - Optional **link** field (always included — even if empty: `"link": ""`)
- **Edit existing questions** by loading via ID
- **Strict input validation**:
  - No double quotes (`"`) allowed in any text field (prevents broken JSON)
  - Minimum 2 choices, all non-empty
  - At least one correct answer required
  - Question and reasoning are mandatory
- **Duplicate ID protection**: prompt to **overwrite** or **auto-assign** next free ID
- **Category & JSON file persistence** when clicking "New Block (Reset)"
- JSON file path + total blocks count shown at the top
- **Preview**, **Copy to clipboard**, **Save / Append** buttons
- Scrollable choices area (useful when adding 6–10 options)

## Screenshots

*(Add 3–5 screenshots here — strongly recommended)*

<!-- Example layout suggestions -->

![Creating a new question](screenshots/creating-new.png)  
*Building a new multiple-correct question*

![Editing by ID](screenshots/edit-existing.png)  
*Loading question ID 47 for modification*

![Category picker mode](screenshots/category-existing.png)  
*Using existing categories from the loaded JSON*

![JSON preview area](screenshots/preview-area.png)

## Requirements

- Python **3.6** or newer
- Tkinter (included by default on Windows/macOS; on Linux: `sudo apt install python3-tk`)

**Zero external pip dependencies.**

## Quick Start

1. Clone or download this repository
2. (Recommended) Place your current `questions.json` from `multiple_choices_exam_demo_tool` in the same folder
3. Run:

```bash
python question_builder.py
# or
python3 question_builder.py