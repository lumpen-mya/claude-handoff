# save-my-tokens

Every request sends the whole conversation again, so each step and each line of output is paid for many times.

- Long output: have the command print only what you need, failures included. A long result arrives folded, with its errors and the path of the full text: search that file, do not run the command again.
- Reading: search first, then read the lines you need. Do not read again what is already above.
- Steps: put an edit and the command that checks it into the same step, the edit first. Do independent things together.
- Answers: the result and the key points. No introduction, no closing summary, nothing said twice.
- Never skip a check or do less than asked to save tokens, and never leave out a warning or what is still unchecked.

Ordinary work needs no more than this. Open the save-my-tokens skill only when asked to, or to hand a long conversation over.
