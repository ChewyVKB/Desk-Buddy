'use strict';
// Everything the robot says in the simulator. Each line is a list of [language, words], and `voice/<name>.mp3` is that
// line in the robot's real voice, made by tools/voice.py. Change a line here and run that script again.
{
  const en = (t) => [['en', t]], fr = (t) => [['fr', t]];

  const LINES = {
    poke: en('Hm? I’m here.'),
    ready: en('Hi. I’m Desk Buddy.'),
    follow: en('I can see you.'),
    wake: en('Yes?'),
    unknown: en('That one goes to the language model, and this demo doesn’t have one here.'),

    // flashcards
    card0: en('the library'), card0b: fr('la bibliothèque'),
    card1: en('I don’t understand'), card1b: fr('je ne comprends pas'),
    card2: en('the grapefruit'), card2b: fr('le pamplemousse'),
    card3: en('to be hungry'), card3b: fr('avoir faim'),
    card0y: [['en', 'That’s it.'], ['fr', 'La bibliothèque.']], card0n: [['en', 'Not quite. It’s'], ['fr', 'la bibliothèque.']],
    card1y: [['en', 'Right.'], ['fr', 'Je ne comprends pas.']], card1n: [['en', 'Not quite. It’s'], ['fr', 'je ne comprends pas.']],
    card2y: [['en', 'Yes.'], ['fr', 'Le pamplemousse.']], card2n: [['en', 'Not quite. It’s'], ['fr', 'le pamplemousse.']],
    card3y: [['en', 'Right.'], ['fr', 'Avoir faim.']], card3n: [['en', 'Not quite. It’s'], ['fr', 'avoir faim.']],
    cardsall: en('Done. All of them right.'), cardssome: en('Done. The missed ones come back tomorrow.'),
    pop: en('Pop quiz? Three quick ones.'), popno: en('Later, then.'),

    // quiz
    quiz0: en('Which organelle makes most of the A T P in an animal cell? A: the nucleus. B: mitochondria. C: rough endoplasmic reticulum. D: golgi apparatus.'),
    quiz0y: en('Yes. Cellular respiration happens there, and that’s where most of it comes from.'),
    quiz0n: en('It’s B, mitochondria. Cellular respiration happens there.'),
    quiz1: en('What do enzymes do to the energy a reaction needs to start? A: raise it. B: lower it. C: leave it the same. D: store it.'),
    quiz1y: en('Yes. They lower it, so the reaction runs faster.'),
    quiz1n: en('It’s B, lower it. That’s why the reaction runs faster.'),
    quiz2: en('Water moves across a cell membrane by. A: osmosis. B: mitosis. C: translation. D: digestion.'),
    quiz2y: en('Yes. It moves toward the side with more dissolved in it.'),
    quiz2n: en('It’s A, osmosis. Water moves toward the side with more dissolved in it.'),
    score0: en('None this time. I made flashcards from all three.'),
    score1: en('One out of three. I made flashcards from the ones you missed.'),
    score2: en('Two out of three. I made a flashcard from the one you missed.'),
    score3: en('Three out of three. Clean sweep.'),

    // homework
    chain: en('Work from the outside in. The outside is sine, so that turns into cosine. Then multiply by the derivative of the inside, which is two x.'),
    hold: en('Hold it up for me.'),
    slip: en('Line two has a slip. Moving the six across changes its sign, so it’s fourteen minus six. What do you get for x?'),
    slipyes: en('That’s it. X is four.'),
    slipno: en('Not yet. Two x is eight, so halve it.'),
    notes: en('Your week four notes say water moves toward the side with more dissolved in it, and that it takes no energy.'),
    due: en('Next up is your French essay, tomorrow.'),

    // French
    talk0: fr('Salut ! Qu’est-ce que tu as fait ce week-end ?'),
    talk1y: fr('Super ! C’était quel film ?'),
    talk1n: fr('Presque ! On dit : je suis allé au cinéma. C’était quel film ?'),
    talk2: fr('J’adore ça ! Tu l’as vu avec qui ?'),
    talk2q: [['en', 'You say'], ['fr', 'de la science-fiction.'], ['fr', 'Et tu l’as vu avec qui ?']],
    talk3: fr('Très bien ! Tu parles de mieux en mieux. On continue demain ?'),
    english: en('Back to English.'),
    say0: fr('Je voudrais un pain au chocolat, s’il vous plaît.'),
    say0n: [['en', 'Nearly. Listen for'], ['fr', 'pain.'], ['en', 'The end is nasal, with no hard N.'], ['fr', 'Je voudrais un pain au chocolat, s’il vous plaît.']],
    say1: fr('Où est la bibliothèque ?'),
    say1n: [['en', 'Nearly. Listen for'], ['fr', 'bibliothèque.'], ['en', 'T H is just a T.'], ['fr', 'Où est la bibliothèque ?']],
    say2: fr('Je ne comprends pas.'),
    say2n: [['en', 'Nearly. Listen for'], ['fr', 'comprends.'], ['en', 'The D and the S are silent.'], ['fr', 'Je ne comprends pas.']],
    clear: en('Very clear.'),
    bravo0: en('That’s practice. We’ll do these again.'),
    bravo1: [['fr', 'Bravo !'], ['en', 'One of three came through clearly.']],
    bravo2: [['fr', 'Bravo !'], ['en', 'Two of three came through clearly.']],
    bravo3: [['fr', 'Bravo !'], ['en', 'All three came through clearly.']],

    // pictures and video
    lighthouse: en('Here’s a lighthouse.'),
    mountains: en('Here’s a wide one.'),
    cell: en('Here’s an animal cell, with labels.'),
    yours: en('Here’s yours.'),
    video: en('Here’s a short one on tides.'),
    sky: en('Sunlight is a mix of colours. Air scatters blue much more than red, so blue reaches you from every part of the sky.'),

    // the day
    today: en('Three things today. French at nine thirty, study group at one, and the dentist at quarter past four.'),
    invite: en('Study group with Ana, Thursday at four. Shall I send the invitation?'),
    sent: en('Sent.'), notsent: en('Okay. Nothing was sent.'),
    remind: en('Okay. In ten seconds.'), stretch: en('Time to stretch.'),
    timer: en('Twenty seconds, starting now.'), timeup: en('Time’s up.'), notimer: en('Timer cancelled.'),
    weather: en('Forty one and partly cloudy. Rain is likely around six, so take a jacket.'),
    list: en('Added milk and eggs.'),

    // messages
    mail: en('Four new. One needs an answer: Professor Laurent moved the essay to Monday, and asks if that works for you.'),
    mailread: en('The essay is now due Monday at noon. They ask if that works for you.'),
    draft: en('Here’s what I’d send. Hold send on my screen.'),
    text: en('Send this to Ana?'),

    // shopping
    found: en('I found a two metre braided one for eleven ninety nine. It’s in your cart.'),
    checkout: en('Hold the button to approve. I’ll hand it to your phone, and you pay there.'),
    phone: en('It’s on your phone. You pay there.'),
    keep: en('Okay. It stays in the cart.'),

    // the lab and the agents
    lab: en('Everything is up except one. Last night’s backup failed.'),
    agentask: en('Claude Code would work in your homelab folder. Hold the button to allow it.'),
    agentgo: en('Claude Code is on it.'),
    agentq: en('Claude Code has a question. The backup disk is full. May it delete copies older than sixty days?'),
    agentdone: en('Claude Code is done. The backup ran, and the script now checks for space first.'),
    agentleft: en('Okay. It leaves them alone, and the backup is still off.'),
    agentno: en('Okay. I won’t start it.'),

    music: en('Something quiet.'),
    alone: en('I lost the hub. Cards, timers and lists still work.'),
    back: en('The hub is back.'),
    cant: en('I can’t reach that without the hub.'),
    night: en('Good night.'),

    // the video's narrator
    tides: en('The Moon pulls on the ocean. On the side that faces it, the water rises in a bulge. On the far side, there is a second bulge. The Earth turns underneath them once a day. So most coasts get two high tides, and two low ones.'),
  };
  window.Buddy = Object.assign(window.Buddy ?? {}, { LINES });
}
