using System;
try { var x = $"SOV-SIGNOFF-{Guid.NewGuid():N[..16].ToUpperInvariant()}"; Console.WriteLine(x); }
catch (Exception ex) { Console.WriteLine(ex.GetType().FullName + ": " + ex.Message); }
