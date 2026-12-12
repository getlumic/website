---
title: "Business Central automation with AI agents | lumic"
description: "lumic works with Microsoft Dynamics 365 Business Central. An agent does one job in it, and a person approves before anything posts."
canonical: https://get-lumic.com/systems/business-central/
last_updated: 2026-12-04
---

# Business Central automation with AI agents | lumic

> lumic works with Microsoft Dynamics 365 Business Central. An agent does one job in it, and a person approves before anything posts.

Source: https://get-lumic.com/systems/business-central/ | Contact: hello@get-lumic.com or (618) 979-6837

# AI agents that work in Business Central.

lumic works with Microsoft Dynamics 365 Business Central. An agent takes one job your team does by hand there, such as turning vendor invoices into purchase invoices or preparing the recurring general journal, and a person on your team approves the work before it posts. lumic builds it on site and keeps it working.

Last reviewed: December 2026

[Book a call](https://cal.com/lumic/20-minute-call) See the jobs

## Built around how your Business Central is set up.

No two Business Central companies share the same dimensions, approval workflows and extensions. A company can use up to eight shortcut dimensions, two of them global, and each account can carry its own defaults. lumic’s FDEs sit beside the person who does the job today and build the agent around those rules.

### An application account, not a person’s login

For API work, the agent signs in through Microsoft Entra as an application account, with permissions that cover its job and nothing more. For work on screens, it has a named user of its own.

- Its own permissions
- Every action logged

### Your approval workflow

The agent can send each purchase invoice for approval, the same way a clerk does. The invoice then waits at Pending Approval until an approver releases it.

- Approvers use Requests to Approve
- The final post stays with you

### Dimensions filled in, not guessed

The agent takes each line’s dimensions from your defaults and from the rules your team gives it. When it cannot tell how to code a line, it hands that line to a person.

- Default dimensions kept
- Unclear lines go to a person

## What an agent can do in Business Central.

### Purchase invoices.

Vendor invoices brought in as incoming documents, made into purchase invoices and matched to posted receipt lines, for a person to approve. [AP automation](https://get-lumic.com/services/ap-automation/)

### Cash receipts and reminders.

Customer payments prepared in the cash receipt journal or the payment reconciliation journal, and reminders drafted for overdue customers for a person to send. [Cash receipts and collections](https://get-lumic.com/services/cash-receipts-and-collections/)

### Recurring general journal.

Month-end entries prepared in a recurring general journal, reversing entries included, and left for the controller to post. [Month-end close](https://get-lumic.com/services/month-end-close/)

### Financial reports.

The financial reports your team already defines, row by row and column by column, pulled each period instead of rebuilt by hand. [Dashboards and reporting](https://get-lumic.com/services/dashboards-and-reporting/)

Scoped per job, in Business Central terms.

- Instead of → With lumic
- Keying every bill by hand → An agent prepares it; you approve
- A long reimplementation project → One job at a time, live in weeks
- Build-and-ghost consultants → A team that stays on

## How the agent gets in.

Business Central has a standard REST API and OData web services, signed in with OAuth through Microsoft Entra. Where a job has an API route, the agent uses it; where it does not, it works through the same pages your team uses. Business Central Online limits how many requests each user sends in a five-minute window, so the agent paces its work. More on screen work: [ERP with no API](https://get-lumic.com/systems/no-api/).

## Can an AI agent enter vendor bills into Business Central?

Yes. A lumic agent can read each vendor invoice, bring it in as an incoming document, create the purchase invoice and pull in the posted receipt lines it belongs to. It flags a price or quantity that differs from the receipt and an invoice number that already exists. By default, the invoice then goes through your approval workflow, and a person posts it.

## Business Central, in plain answers.

### Does an agent respect Business Central dimensions?

Yes. A dimension set to Code Mandatory stops any posting that lacks it, and a blocked dimension combination stops a wrong pairing. The agent works inside the same rules as your staff.

### Does the agent need a staff member’s Business Central login?

No. For API work, Microsoft documents service-to-service sign-in, which uses an application account that needs no user license. Work on screens uses a user of its own, never a staff member’s. Its access can be paused or revoked at any time.

### Does it replace Business Central or Microsoft’s own AI features?

No. The agent works inside the Business Central you run. Microsoft’s built-in features fit when they already cover the job in your edition; a custom agent fits when the job crosses two systems or follows a rule your business made.

### How does a Business Central project start?

It starts with a 20-minute call. Then comes a day on site in Greater St. Louis, or a few hours of recorded workflow sessions anywhere else in the United States, and after that a written proposal.

### Free consultation.

Consulting, training and evaluations: hourly, by the day or scoped. Rates on the intro call.

On-site work $1,500/day, credited toward phase one.

Managed AI from $250 to $5,000 a month, depending on scope.

Monthly pricing covers running and supporting your agents. The build is a separate, one-time cost, priced in the written proposal.

Final pricing depends on your workflow and systems. These figures are starting points, not quotes.

[Book a call to talk real pricing](https://cal.com/lumic/20-minute-call) [See pricing](https://get-lumic.com/pricing/)

- At a glance
- Consultation Free
- Consulting and training Hourly, daily or scoped
- On-site work $1,500/day
- The build One-time, in the proposal
- Running and support Monthly

## Related

- [AI for ERP: systems lumic works with](https://get-lumic.com/systems/)
- [ERP with no API](https://get-lumic.com/systems/no-api/)
- [AP automation](https://get-lumic.com/services/ap-automation/)
- [How lumic works](https://get-lumic.com/how-lumic-works/)

## Based in St. Louis. Start with a conversation.

[Book a call](https://cal.com/lumic/20-minute-call) or write to lumic [hello@get-lumic.com](mailto:hello@get-lumic.com?subject=lumic%20intro%20call)

Every engagement is led by a senior FDE.

How to start

A 20‑minute call. You walk the team through the work your people do by hand.

Consulting by the hour or the day. Zoom calls anywhere in the United States, or a day in your office in Greater St. Louis. Training, workflow sessions or an evaluation of your stack.

A written proposal. What lumic would build, the timeline, and the cost.

---

© 2026 lumicServing Greater St. Louis, Missouri and IllinoisPrivacy
