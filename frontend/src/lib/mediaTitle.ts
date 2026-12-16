// Display labels for the seven demo records. API titles and indexed inputs stay neutral.
const fieldNotes: Record<string, string> = {
  'Field Notes 01': 'Steam at Vatican Station',
  'Field Notes 02': 'Washington, D.C. in Motion',
  'Field Notes 03': 'Flapjack Octopus on the Seafloor',
  'Field Notes 04': 'Lava Flow at Kīlauea',
  'Field Notes 05': 'Skatepark Shove-it',
  'Field Notes 06': 'Elephants at a Watering Hole',
  'Field Notes 07': 'Apollo 13 Recovery',
}

export const mediaTitle = (title: string) => fieldNotes[title] ?? title
