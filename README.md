- In one sentence: IHM to run monte carlo analysis on xpf files
The idea is to take a base trajectory (either as xpf, log or command file) and systematically modify it, 
then we can test PostProIns/ALIX on a large sample size of modified trajectories.
The basic test pipeline is to use GenDI to modify a trajectory and then use PostProINS on the modified trajectory. Then we can use navdiff to compare the postpro output to the gendi output, then we can generate stats like rms, then make plots, etc..
# Features
## Options
GenDI and PostProINS rely on xml parameter files: with hipat we can dynamically modify these files and create options. i.e. enable accelerometer bias, add a gnss cut, add time correlated noise on the gnss, turn on OptimWithAllKalmanStates on the merge, etc., and we can add more than one of these modifications at a time and toggle them individually.
## Scenarios
GenDI can create a modified trajectory. Example: change the constant error on the bias of the accelerometer. So a scenario is a set of enabled options, and a number of variants. so I can enable my gnss cut and time correlated noise, and run 100 variants where the params will be slightly differnet. part of the options is parsing normal distributions: i can set something like `<constantError = "N(0,0.02)"/>` which is parsed, and if say we are running 100 variants, will each time have a different value corresponding to a normal disribution with mean 0 and sd 0.02. \\
Of course we can define multiple scenarios with different options enabled.  
## Test Cases
After the scenarios have been generated and run through postproins, they are analyzed according to *test cases*: here you can choose parameters like which plots to draw, on which variable, whether to look at the forward or the merge, at how many sigma do we define our bounds etc. Then in the plots it will superimpose all the scenarios that belong to a given test case so that you can see the difference.
## Execution
here you can select which test cases to execute, then when you hit run it will combined generate the scenarios that those test cases require and run the test case, and give you your report pdf. there are progress bars to see estimated execution time, the process runs asynchronously so you can close the gui and open it again without interrupting tests. you can see the log file if you want 
### Remote Execution (WIP)
Not finished with development, allows you to execute tests on a remote ssh server because they can easily take multiple hours/days
## Plot View
To see details of figures, you can select any figure that is a part of the pdf (and other test cases you have generated before) and open them in interactive view; gid view lets you see which scenario you are clicking on if, say ,you are plotting 100 scenarios on the same plot.
## Projects
information like scenarios, test cases, options are stored in a project folder that can live anywhere on your computer, you can open a project, create new, save, save as, and send to other people who also have the software and it should display correctly. however everyone has to configure paths to postproins etc. for their own computer, this 

## Installer
The code is on git but there is also an installer that will set everything up