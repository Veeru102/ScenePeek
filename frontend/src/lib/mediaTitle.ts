// Display labels for demo records. API titles and indexed inputs stay neutral.
const demoTitles: Record<string, string> = {
  'Field Notes 01': 'Steam at Vatican Station',
  'Field Notes 02': 'Washington, D.C. in Motion',
  'Field Notes 03': 'Flapjack Octopus on the Seafloor',
  'Field Notes 04': 'Lava Flow at Kīlauea',
  'Field Notes 05': 'Skatepark Shove-it',
  'Field Notes 06': 'Elephants at a Watering Hole',
  'Field Notes 07': 'Apollo 13 Recovery',
  'Scene Reel 01': 'Kīlauea Lava Fountains',
  'Scene Reel 02': 'Artemis I at Liftoff',
  'Scene Reel 03': 'Flapjack Octopus',
  'Scene Reel 04': 'Canadarm2 Captures Dragon',
  'Scene Reel 05': 'Washington, D.C. in Motion',
}

export const mediaTitle = (title: string) => demoTitles[title] ?? title
