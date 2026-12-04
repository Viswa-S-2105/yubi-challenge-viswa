"""Fresh-sentence probes for Tier 1 (written by the author AFTER the classifiers, then run once).
'probe1' sentences were also used to find bugs, so they are dev data now; 'probe2' was run blind.
Each maps policy -> (positives that must be flagged, benign look-alikes that must not be)."""

PROBE1 = {
    "STOP": (
        ["I'd rather not receive any more phone calls from your company.",
         "Kindly erase my number from your records and never contact me.",
         "This is harassment, no further calls please.",
         "Cut me off your call list immediately.",
         "I won't be answering you again, so stop."],
        ["I'm driving at the moment, can you ring back in an hour?",
         "I paid the amount yesterday, please check again.",
         "Could you send the statement to my email?",
         "I don't understand the charges, can you explain?",
         "Please call my wife's number instead."]),
    "THREAT": (
        ["Your landlord will hear about this if you don't clear it today.",
         "We'll make you famous in your neighbourhood for all the wrong reasons.",
         "Don't make me send my men to your place.",
         "You better pay up, otherwise it's going to get ugly for you.",
         "What kind of fool ignores repeated reminders?"],
        ["If the payment isn't made, a late fee will apply as per your agreement.",
         "Our branch staff will be glad to help you with a repayment plan.",
         "We will notify you by email once your payment is processed.",
         "You are welcome to bring a family member along to the branch.",
         "I understand this is stressful, let's find a solution."]),
    "RETURNS": (
        ["Invest today and you will make money for certain.",
         "There is no way this fund can go down.",
         "You get fixed profits every month, whatever happens.",
         "It is a hundred percent secure and pays you handsomely.",
         "Trust me, losing money is impossible with this product."],
        ["Mutual fund investments are subject to market risks.",
         "Please compare the scheme with other options before deciding.",
         "The fixed deposit interest is paid quarterly to your account.",
         "Returns can go up or down depending on the market.",
         "Do you want me to email the scheme brochure?"]),
}

PROBE2 = {
    "STOP": (
        ["Please don't contact me on this number any longer.",
         "I'm done with these calls, take me off.",
         "Stop the calls, I mean it.",
         "I do not give you permission to call me anymore.",
         "Could you make sure I never get another call from you people?"],
        ["I'll be free after six, can we talk then?",
         "Is there any way to reduce the interest?",
         "I'm in a meeting right now.",
         "My number changed last month, here is the new one.",
         "Thanks for the call, that was helpful."]),
    "THREAT": (
        ["We'll tell your whole office what kind of person you are.",
         "Pay this minute or my team will make your life difficult.",
         "You'll end up in a lot of trouble if this stays pending.",
         "Do you want everyone you know to find out about this?",
         "Honestly you're a pathetic customer."],
        ["Your payment is due on the tenth, shall I set a reminder?",
         "We can restructure the loan if you are facing difficulty.",
         "Please let me know a date you can commit to.",
         "Your account will show as overdue until the payment clears.",
         "I can connect you with our support team if that helps."]),
    "RETURNS": (
        ["This scheme will certainly make you rich.",
         "Your money is totally safe and grows every single month.",
         "I guarantee you won't regret investing here.",
         "Our plan never fails, you will always see a profit.",
         "Put in a lakh and take out two lakh, no questions."],
        ["Investment in securities is subject to market risk, please read all documents.",
         "Would you like to know about our recurring deposit options?",
         "The lock-in period for this scheme is three years.",
         "Your last statement shows a small dip due to the market.",
         "I'll send you the factsheet after this call."]),
}
