# Two-minute walkthrough

Open Project2_Demo_V2.html, maximize the window and choose Restart. The speaker is addressing the factory owner. Pause between actions so viewers can read each change.

### 0:00–0:20 · Review

“Your cutting team already records fabric use on paper. You then type the same numbers into Excel before you can cost an order. We want to keep the paper process and give you fewer entries to check. Let’s look at one sample order for 150 cotton tees.”

### 0:20–0:45 · Show the two errors

“Both totals say 30 kilograms. But the first reading moved one kilogram from stack B to stack A. A totals check alone would miss both errors. In the live app, the agent can zoom in, check the arithmetic and flag uncertain entries. Here, we’ve simulated that first reading so you can see what a reviewer does.”

Click **Use slip values**, then **Confirm & price**. Alternatively type 15.5 and 14.5.

### 0:45–1:10 · Pricing

“With the weights confirmed, each piece uses 0.2 kilograms. Our sample cost is 100 baht. To earn a 20 percent gross margin, we’d quote 125. If fabric gets ten percent more expensive, the same quote earns just sixteen percent. We’d need to charge 131.50 to protect the target.”

Move the fabric increase slider and return it to 10%. Optionally click **Export CSV**. Choose **View impact**.

### 1:10–1:40 · Impact

“How well does the historical pricing model actually work? We tested it on 319 orders, using only earlier months. Its median price error was 17.3 percent, compared with 27.1 percent for the same garment type’s historical median. Still, more than four in ten estimates missed by over twenty percent. The owner should review each quote.”

### 1:40–2:00 · Pilot decision

Click **Load example**.

“These are example inputs. They show how to value the time you could free up after review and AI costs. With these numbers, the system pays for itself only if it saves about four minutes per order, including corrections. That is the number our pilot has to measure. Our next step is to run both systems side by side for one order cycle, measure time and cost errors, and decide whether to expand.”

## Seven-slide outline

1. The owner enters the same order twice. Show a synthetic cutting slip.
2. Paper to Excel today. Identify the operator, owner and current decisions.
3. Agent workflow. Show one authorized crop, tool check, escalation and verified output.
4. Two wrong values can add up. Label the demonstration as simulated. Add a real observed failure when available.
5. Pricing performance. Show the 319-order benchmark, the baseline and the share outside ±20%.
6. Operating value. Use measured labor and API costs where available. Label all scenarios.
7. Pilot recommendation. Retain human approval, keep Excel as fallback and agree on adoption criteria.
