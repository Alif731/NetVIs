using Microsoft.UI.Xaml;

namespace NetVis.UI
{
    public partial class App : Application
    {
        // This static property will hold our main window instance
        public static Window? MainWindow { get; private set; }

        public App()
        {
            this.InitializeComponent();
        }

        protected override void OnLaunched(LaunchActivatedEventArgs args)
        {
            MainWindow = new MainWindow();
            MainWindow.Activate();
        }
    }
}
